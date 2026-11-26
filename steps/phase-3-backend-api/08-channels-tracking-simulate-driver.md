# Step 3.08 — Channels Tracking + `simulate_driver`

**Phase 3: Backend API — Day 22 of 22**  
**Status:** READY TO IMPLEMENT  
**Depends on:** Step 3.07 (Pakyawan grouping) — COMPLETE (228 tests passing)  
**Estimated effort:** 4–6 hours

---

## 1. Purpose

Add **real-time trip tracking** via Django Channels (WebSockets) and a **`simulate_driver` management command** that drives a vehicle through every leg of a multi-leg trip chain — including Pakyawan group pickups — emitting position updates that any subscribed passenger/client can consume.

Deliverables:
- `apps/rides/consumers.py` — `TripTrackingConsumer` (authenticated WebSocket)
- `apps/rides/routing.py` — WebSocket URL routes
- Updated `config/asgi.py` — mount Channels router alongside HTTP
- `apps/rides/management/commands/simulate_driver.py` — drive a ride through all legs
- Tests covering consumer auth, position broadcast, and simulate_driver happy path

---

## 2. Design Context (from `database/schema_listing.md`)

### Table 23 — `TRIP_TRACKING` (Saarng Jeep?)

| Column | Type | Key | References |
|--------|------|-----|------------|
| track_id | BIGINT | PK | — |
| ride_id | UUID | NOT NULL, FK | RIDE.ride_id |
| latitude | DECIMAL(9,6) | NOT NULL | — |
| longitude | DECIMAL(9,6) | NOT NULL | — |
| recorded_at | DATETIME | NOT NULL | — |

> **Cardinality:** `RIDE → TRIP_TRACKING` is **1 : 0..*** — one ride can have many position pings.

The model already exists in `apps/rides/models.py`:

```python
class TripTracking(models.Model):
    ride = models.ForeignKey(Ride, on_delete=models.CASCADE, related_name="trackings")
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "TRIP_TRACKING"
        ordering = ["-recorded_at"]
```

> No migration needed — the table was created in migration `0003`.

---

## 3. Channels Configuration (already present)

`config/settings.py` already contains:

```python
# Channels
ASGI_APPLICATION = "config.asgi.application"
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [os.getenv("REDIS_URL", "redis://localhost:6379/0")],
        },
    },
}

# Cache uses DB 1
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv("REDIS_URL", "redis://localhost:6379/1"),
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
    }
}
```

Redis runs on **two databases**:
- **DB 0** — Channels layer (pub/sub for WebSocket groups)
- **DB 1** — Django cache (sessions, throttle, etc.)

---

## 4. WebSocket Protocol

### Connection

```
WS  wss://api.sakay.ph/ws/tracking/{ride_id}/
Headers: Authorization: Token <driver_or_passenger_token>
```

> Token is the standard DRF `TokenAuthentication` key (`rest_framework.authtoken`).

### Messages

#### Client → Server (driver only)
```json
{ "type": "position", "lat": 14.5995, "lng": 120.9842 }
```

#### Server → Client (both driver & passenger)
```json
{ "type": "position", "lat": 14.5995, "lng": 120.9842, "ts": "2026-11-21T10:30:00Z" }
```

#### Server → Client (state changes)
```json
{ "type": "state", "status": "DRIVER_EN_ROUTE", "leg_no": 1 }
{ "type": "state", "status": "ONGOING", "leg_no": 2 }
{ "type": "state", "status": "COMPLETED" }
```

#### Server → Client (error)
```json
{ "type": "error", "code": "UNAUTHORIZED", "message": "Invalid token" }
{ "type": "error", "code": "FORBIDDEN", "message": "Only driver or passenger of this ride may connect" }
```

### Channel Groups

- Group name: `ride_{ride_id}` — both driver and passenger join
- Only the **driver** may send `position` messages
- **Passenger** (and driver) receive all broadcasts

---

## 5. Implementation Tasks

### 5.1 Create `apps/rides/consumers.py`

```python
"""
WebSocket consumer for real-time trip tracking.

Authentication: DRF TokenAuthentication via query string or Authorization header.
Authorization: Only the ride's driver or passenger may connect.
"""
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from rest_framework.authtoken.models import Token


class TripTrackingConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for trip position updates.
    
    Protocol:
    - Client connects with ?token=<key> or Authorization: Token <key>
    - Server validates token and checks ride membership
    - Driver sends: {"type": "position", "lat": ..., "lng": ...}
    - Server broadcasts to group: {"type": "position", "lat": ..., "lng": ..., "ts": ...}
    - Server broadcasts state changes: {"type": "state", "status": ..., "leg_no": ...}
    """
    
    async def connect(self):
        self.ride_id = self.scope["url_route"]["kwargs"]["ride_id"]
        self.group_name = f"ride_{self.ride_id}"
        
        # Authenticate via query string or header
        self.user = await self._get_user_from_token()
        if self.user is None or isinstance(self.user, AnonymousUser):
            await self.close(code=4001)  # Unauthorized
            return
        
        # Authorize: must be driver or passenger of this ride
        authorized = await self._check_ride_membership(self.user, self.ride_id)
        if not authorized:
            await self.close(code=4003)  # Forbidden
            return
        
        # Join the ride group
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        
        # Send current ride state on connect
        ride_state = await self._get_ride_state(self.ride_id)
        await self.send(text_data=json.dumps({
            "type": "state",
            **ride_state
        }))

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        """Handle incoming position updates from driver."""
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                "type": "error",
                "code": "INVALID_JSON",
                "message": "Invalid JSON payload"
            }))
            return
        
        msg_type = data.get("type")
        
        if msg_type == "position":
            await self._handle_position(data)
        else:
            await self.send(text_data=json.dumps({
                "type": "error",
                "code": "UNKNOWN_MESSAGE_TYPE",
                "message": f"Unknown message type: {msg_type}"
            }))

    async def _handle_position(self, data):
        """Process position update from driver."""
        # Only driver can send positions
        is_driver = await self._is_driver(self.user, self.ride_id)
        if not is_driver:
            await self.send(text_data=json.dumps({
                "type": "error",
                "code": "FORBIDDEN",
                "message": "Only the driver may send position updates"
            }))
            return
        
        lat = data.get("lat")
        lng = data.get("lng")
        
        if lat is None or lng is None:
            await self.send(text_data=json.dumps({
                "type": "error",
                "code": "INVALID_POSITION",
                "message": "lat and lng are required"
            }))
            return
        
        # Validate coordinate ranges
        try:
            lat = float(lat)
            lng = float(lng)
            if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                raise ValueError
        except (ValueError, TypeError):
            await self.send(text_data=json.dumps({
                "type": "error",
                "code": "INVALID_POSITION",
                "message": "lat must be [-90,90], lng must be [-180,180]"
            }))
            return
        
        # Persist to TRIP_TRACKING
        await self._save_position(self.ride_id, lat, lng)
        
        # Broadcast to all group members (driver + passenger)
        await self.channel_layer.group_send(self.group_name, {
            "type": "position_update",
            "lat": lat,
            "lng": lng,
        })

    async def position_update(self, event):
        """Handler for group_send position broadcasts."""
        await self.send(text_data=json.dumps({
            "type": "position",
            "lat": event["lat"],
            "lng": event["lng"],
            "ts": event.get("ts"),  # added by _save_position
        }))

    async def state_change(self, event):
        """Handler for group_send state broadcasts."""
        await self.send(text_data=json.dumps({
            "type": "state",
            "status": event["status"],
            "leg_no": event.get("leg_no"),
        }))

    # ──────────────────────────────────────────────────────────────
    # Database helpers (sync → async)
    # ──────────────────────────────────────────────────────────────
    
    @database_sync_to_async
    def _get_user_from_token(self):
        # Try query string first: ?token=xxx
        query_string = self.scope.get("query_string", b"").decode()
        token_key = None
        if "token=" in query_string:
            token_key = query_string.split("token=")[1].split("&")[0]
        
        # Fallback to Authorization header
        if not token_key:
            headers = dict(self.scope.get("headers", []))
            auth_header = headers.get(b"authorization", b"").decode()
            if auth_header.startswith("Token "):
                token_key = auth_header[6:]
        
        if not token_key:
            return None
        
        try:
            token = Token.objects.select_related("user").get(key=token_key)
            return token.user
        except Token.DoesNotExist:
            return None

    @database_sync_to_async
    def _check_ride_membership(self, user, ride_id):
        from apps.rides.models import Ride
        from apps.accounts.models import Passenger, Driver
        
        try:
            ride = Ride.objects.select_related("driver__user", "passenger__user").get(ride_id=ride_id)
        except Ride.DoesNotExist:
            return False
        
        # Passenger check
        if hasattr(user, "passenger") and ride.passenger_id == user.passenger.passenger_id:
            return True
        
        # Driver check
        if hasattr(user, "driver") and ride.driver_id == user.driver.driver_id:
            return True
        
        return False

    @database_sync_to_async
    def _is_driver(self, user, ride_id):
        from apps.rides.models import Ride
        from apps.accounts.models import Driver
        
        if not hasattr(user, "driver"):
            return False
        
        try:
            ride = Ride.objects.get(ride_id=ride_id)
            return ride.driver_id == user.driver.driver_id
        except Ride.DoesNotExist:
            return False

    @database_sync_to_async
    def _get_ride_state(self, ride_id):
        from apps.rides.models import Ride, RideStatus
        
        try:
            ride = Ride.objects.select_related("driver").get(ride_id=ride_id)
            return {
                "status": ride.status,
                "leg_no": ride.legs.filter(status__in=[RideStatus.DRIVER_EN_ROUTE, RideStatus.ONGOING]).first().leg_no if ride.legs.exists() else None,
            }
        except Ride.DoesNotExist:
            return {"status": "UNKNOWN", "leg_no": None}

    @database_sync_to_async
    def _save_position(self, ride_id, lat, lng):
        from apps.rides.models import TripTracking
        from django.utils import timezone
        
        tracking = TripTracking.objects.create(
            ride_id=ride_id,
            latitude=lat,
            longitude=lng,
        )
        # Return timestamp for broadcast
        return tracking.recorded_at.isoformat()
```

---

### 5.2 Create `apps/rides/routing.py`

```python
"""
WebSocket URL routing for rides app.
"""
from django.urls import re_path
from apps.rides.consumers import TripTrackingConsumer

websocket_urlpatterns = [
    re_path(r"ws/tracking/(?P<ride_id>[0-9a-f-]+)/$", TripTrackingConsumer.as_asgi()),
]
```

---

### 5.3 Update `config/asgi.py`

Replace the current file with:

```python
"""
ASGI config for Sakay.ph project.

Mounts both Django HTTP and Channels WebSocket applications.
"""
import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from apps.rides import routing as rides_routing

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Initialize Django ASGI application early to ensure the AppRegistry
# is populated before importing code that may import ORM models.
django_asgi_app = get_asgi_application()

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AuthMiddlewareStack(
        URLRouter(rides_routing.websocket_urlpatterns)
    ),
})
```

> **Why `AuthMiddlewareStack`?** It populates `scope["user"]` from the session/cookie. Since we use **token auth via query string/header** in the consumer itself, the middleware is harmless and keeps the stack standard for any future session-based WS endpoints.

---

### 5.4 Create `simulate_driver` Management Command

Location: `apps/rides/management/commands/simulate_driver.py`

```python
"""
Management command to simulate a driver moving through a multi-leg ride.

Usage:
    python manage.py simulate_driver <ride_id> --driver-id <driver_uuid> [--interval 2] [--steps 5]

Behavior:
- Loads the ride and all its legs (ordered by leg_no)
- For each leg:
    1. Sets ride/leg status to DRIVER_EN_ROUTE
    2. Interpolates positions from leg origin → destination
    3. Emits position updates via Channels group_send
    4. On arrival: sets leg status to ONGOING
    5. After dwell time: sets leg status to COMPLETED
- After final leg: sets ride status to COMPLETED
- Handles Pakyawan groups: when leg has a Pakyawan group, simulates
  picking up additional passengers at the group's direction waypoint
"""
import asyncio
import json
import math
import time
from decimal import Decimal
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from channels.layers import get_channel_layer

from apps.rides.models import Ride, RideLeg, RideStatus, PakyawanGroup
from apps.accounts.models import Driver


def interpolate_points(lat1, lng1, lat2, lng2, steps):
    """Generate intermediate lat/lng points between two coordinates."""
    points = []
    for i in range(steps + 1):
        t = i / steps
        lat = lat1 + (lat2 - lat1) * t
        lng = lng1 + (lng2 - lng1) * t
        points.append((lat, lng))
    return points


class Command(BaseCommand):
    help = "Simulate a driver driving through all legs of a ride"

    def add_arguments(self, parser):
        parser.add_argument("ride_id", type=str, help="Ride UUID")
        parser.add_argument("--driver-id", type=str, required=True, help="Driver UUID")
        parser.add_argument("--interval", type=float, default=2.0, help="Seconds between position updates")
        parser.add_argument("--steps", type=int, default=10, help="Interpolation steps per leg")
        parser.add_argument("--dwell", type=float, default=3.0, help="Seconds to wait at each stop")

    def handle(self, *args, **options):
        ride_id = options["ride_id"]
        driver_id = options["driver_id"]
        interval = options["interval"]
        steps = options["steps"]
        dwell = options["dwell"]

        try:
            ride_uuid = UUID(ride_id)
            driver_uuid = UUID(driver_id)
        except ValueError:
            raise CommandError("ride_id and driver-id must be valid UUIDs")

        # Validate ride and driver
        try:
            ride = Ride.objects.select_related("driver", "passenger").get(ride_id=ride_uuid)
        except Ride.DoesNotExist:
            raise CommandError(f"Ride {ride_id} not found")

        try:
            driver = Driver.objects.get(driver_id=driver_uuid)
        except Driver.DoesNotExist:
            raise CommandError(f"Driver {driver_id} not found")

        if ride.driver_id != driver_uuid:
            raise CommandError(f"Driver {driver_id} is not assigned to ride {ride_id}")

        if ride.status in [RideStatus.COMPLETED, RideStatus.CANCELLED]:
            raise CommandError(f"Ride {ride_id} is already {ride.status}")

        legs = list(ride.legs.order_by("leg_no"))
        if not legs:
            raise CommandError(f"Ride {ride_id} has no legs")

        self.stdout.write(f"Starting simulation for ride {ride_id} ({len(legs)} leg(s))")
        self.stdout.write(f"Driver: {driver.user.full_name} ({driver_id})")
        self.stdout.write(f"Interval: {interval}s, Steps per leg: {steps}, Dwell: {dwell}s")

        # Get channel layer for broadcasting
        channel_layer = get_channel_layer()
        group_name = f"ride_{ride_id}"

        async def broadcast_position(lat, lng, leg_no, status):
            """Send position update to WebSocket group."""
            await channel_layer.group_send(group_name, {
                "type": "position_update",
                "lat": lat,
                "lng": lng,
                "ts": time.time(),
            })
            # Also send state change if status differs
            await channel_layer.group_send(group_name, {
                "type": "state_change",
                "status": status,
                "leg_no": leg_no,
            })

        async def run_simulation():
            for leg in legs:
                leg_no = leg.leg_no
                self.stdout.write(f"\n=== Leg {leg_no}: {leg.mode_code} ===")
                self.stdout.write(f"  Origin: ({leg.origin_location.latitude}, {leg.origin_location.longitude})")
                self.stdout.write(f"  Dest:   ({leg.dest_location.latitude}, {leg.dest_location.longitude})")

                # Check for Pakyawan group on this leg
                pakyawan_group = None
                try:
                    pakyawan_group = PakyawanGroup.objects.get(ride_id=ride_id, leg_no=leg_no)
                    self.stdout.write(f"  Pakyawan group: {pakyawan_group.group_id} ({pakyawan_group.matched_seats}/{pakyawan_group.max_seats} seats)")
                except PakyawanGroup.DoesNotExist:
                    pass

                # 1. DRIVER_EN_ROUTE to origin
                leg.status = RideStatus.DRIVER_EN_ROUTE
                leg.save(update_fields=["status"])
                ride.status = RideStatus.DRIVER_EN_ROUTE
                ride.save(update_fields=["status"])

                await broadcast_position(
                    float(leg.origin_location.latitude),
                    float(leg.origin_location.longitude),
                    leg_no,
                    RideStatus.DRIVER_EN_ROUTE,
                )

                # Interpolate from origin → destination
                origin_lat = float(leg.origin_location.latitude)
                origin_lng = float(leg.origin_location.longitude)
                dest_lat = float(leg.dest_location.latitude)
                dest_lng = float(leg.dest_location.longitude)

                points = interpolate_points(origin_lat, origin_lng, dest_lat, dest_lng, steps)

                for i, (lat, lng) in enumerate(points):
                    await broadcast_position(lat, lng, leg_no, RideStatus.DRIVER_EN_ROUTE)
                    if i < len(points) - 1:  # Don't sleep after final point
                        await asyncio.sleep(interval)

                # 2. Arrived at destination → ONGOING
                leg.status = RideStatus.ONGOING
                leg.save(update_fields=["status"])
                ride.status = RideStatus.ONGOING
                ride.save(update_fields=["status"])

                await broadcast_position(dest_lat, dest_lng, leg_no, RideStatus.ONGOING)

                # If Pakyawan group exists, simulate pickup at direction waypoint
                if pakyawan_group and pakyawan_group.group_status == "DISPATCHED":
                    self.stdout.write(f"  Simulating Pakyawan pickup at direction waypoint...")
                    # In real app, direction would be a coordinate; here we just log
                    pakyawan_group.group_status = "COMPLETED"
                    pakyawan_group.matched_seats = pakyawan_group.max_seats
                    pakyawan_group.save(update_fields=["group_status", "matched_seats"])

                # Dwell at stop
                await asyncio.sleep(dwell)

                # 3. Leg COMPLETED
                leg.status = RideStatus.COMPLETED
                leg.save(update_fields=["status"])

                await broadcast_position(dest_lat, dest_lng, leg_no, RideStatus.COMPLETED)

                self.stdout.write(f"  Leg {leg_no} COMPLETED")

            # All legs done → ride COMPLETED
            ride.status = RideStatus.COMPLETED
            ride.save(update_fields=["status"])

            await broadcast_position(dest_lat, dest_lng, None, RideStatus.COMPLETED)
            self.stdout.write(f"\n✅ Ride {ride_id} COMPLETED")

        # Run the async simulation
        asyncio.run(run_simulation())
```

---

### 5.5 Add Tests

Create `backend/tests/test_channels_tracking.py`:

```python
"""
Tests for Channels trip tracking consumer and simulate_driver command.
"""
import json
import pytest
from channels.testing import WebsocketCommunicator
from channels.layers import get_channel_layer
from django.test import override_settings
from apps.rides.consumers import TripTrackingConsumer
from apps.rides.models import Ride, RideLeg, RideStatus, TripTracking
from apps.accounts.models import Passenger, Driver, User
from apps.rides.management.commands.simulate_driver import Command as SimulateDriverCommand


# Use in-memory channel layer for tests
@pytest.fixture(autouse=True)
def use_in_memory_channel_layer(settings):
    settings.CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        }
    }


@pytest.mark.django_db
@pytest.mark.asyncio
class TestTripTrackingConsumer:
    """WebSocket consumer authentication and message handling."""

    async def _create_ride_with_users(self):
        """Helper to create a ride with passenger and driver."""
        # Passenger
        p_user = await User.objects.acreate(
            username="passenger1", phone="09171234567", full_name="Passenger One"
        )
        passenger = await Passenger.objects.acreate(
            passenger_id=p_user.user_id, user=p_user, home_address="Home", gcash_number="09171234567"
        )

        # Driver
        d_user = await User.objects.acreate(
            username="driver1", phone="09181234567", full_name="Driver One"
        )
        driver = await Driver.objects.acreate(
            driver_id=d_user.user_id, user=d_user, license_number="LIC123",
            accreditation_status="VERIFIED", is_online=True
        )

        # Ride
        ride = await Ride.objects.acreate(
            passenger=passenger, driver=driver, status=RideStatus.MATCHED
        )

        # Leg
        from apps.rides.models import Location, RideModeLookup
        origin = await Location.objects.acreate(
            latitude=14.5995, longitude=120.9842, city="Manila"
        )
        dest = await Location.objects.acreate(
            latitude=14.5547, longitude=121.0244, city="Makati"
        )
        mode = await RideModeLookup.objects.aget(mode_code="CAR")
        
        await RideLeg.objects.acreate(
            ride=ride, leg_no=1, mode_code=mode,
            origin_location=origin, dest_location=dest,
            fare=100.00, status=RideStatus.MATCHED
        )

        return ride, passenger, driver, p_user, d_user

    async def test_connect_with_valid_token_as_passenger(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users()
        from rest_framework.authtoken.models import Token
        token = await Token.objects.acreate(user=p_user)

        communicator = WebsocketCommunicator(
            TripTrackingConsumer.as_asgi(),
            f"/ws/tracking/{ride.ride_id}/?token={token.key}"
        )
        connected, subprotocol = await communicator.connect()
        assert connected is True

        # Should receive initial state
        response = await communicator.receive_json_from()
        assert response["type"] == "state"
        assert response["status"] == "MATCHED"

        await communicator.disconnect()

    async def test_connect_with_valid_token_as_driver(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users()
        from rest_framework.authtoken.models import Token
        token = await Token.objects.acreate(user=d_user)

        communicator = WebsocketCommunicator(
            TripTrackingConsumer.as_asgi(),
            f"/ws/tracking/{ride.ride_id}/?token={token.key}"
        )
        connected, _ = await communicator.connect()
        assert connected is True
        await communicator.disconnect()

    async def test_reject_invalid_token(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users()

        communicator = WebsocketCommunicator(
            TripTrackingConsumer.as_asgi(),
            f"/ws/tracking/{ride.ride_id}/?token=invalid"
        )
        connected, _ = await communicator.connect()
        assert connected is False

    async def test_reject_unauthorized_user(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users()
        
        # Create a third user not related to the ride
        other_user = await User.objects.acreate(
            username="other", phone="09991234567", full_name="Other User"
        )
        from rest_framework.authtoken.models import Token
        token = await Token.objects.acreate(user=other_user)

        communicator = WebsocketCommunicator(
            TripTrackingConsumer.as_asgi(),
            f"/ws/tracking/{ride.ride_id}/?token={token.key}"
        )
        connected, _ = await communicator.connect()
        assert connected is False

    async def test_driver_can_send_position(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users()
        from rest_framework.authtoken.models import Token
        token = await Token.objects.acreate(user=d_user)

        communicator = WebsocketCommunicator(
            TripTrackingConsumer.as_asgi(),
            f"/ws/tracking/{ride.ride_id}/?token={token.key}"
        )
        await communicator.connect()

        # Send position
        await communicator.send_json_to({
            "type": "position",
            "lat": 14.6000,
            "lng": 120.9850
        })

        # Should receive broadcast back
        response = await communicator.receive_json_from()
        assert response["type"] == "position"
        assert response["lat"] == 14.6000
        assert response["lng"] == 120.9850
        assert "ts" in response

        # Should be persisted in DB
        trackings = await TripTracking.objects.filter(ride=ride).acount()
        assert trackings == 1

        await communicator.disconnect()

    async def test_passenger_cannot_send_position(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users()
        from rest_framework.authtoken.models import Token
        token = await Token.objects.acreate(user=p_user)

        communicator = WebsocketCommunicator(
            TripTrackingConsumer.as_asgi(),
            f"/ws/tracking/{ride.ride_id}/?token={token.key}"
        )
        await communicator.connect()

        # Passenger tries to send position
        await communicator.send_json_to({
            "type": "position",
            "lat": 14.6000,
            "lng": 120.9850
        })

        # Should receive error
        response = await communicator.receive_json_from()
        assert response["type"] == "error"
        assert response["code"] == "FORBIDDEN"

        await communicator.disconnect()

    async def test_invalid_position_rejected(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users()
        from rest_framework.authtoken.models import Token
        token = await Token.objects.acreate(user=d_user)

        communicator = WebsocketCommunicator(
            TripTrackingConsumer.as_asgi(),
            f"/ws/tracking/{ride.ride_id}/?token={token.key}"
        )
        await communicator.connect()

        # Missing lat/lng
        await communicator.send_json_to({"type": "position"})
        response = await communicator.receive_json_from()
        assert response["type"] == "error"
        assert response["code"] == "INVALID_POSITION"

        # Out of range
        await communicator.send_json_to({"type": "position", "lat": 100, "lng": 200})
        response = await communicator.receive_json_from()
        assert response["type"] == "error"
        assert response["code"] == "INVALID_POSITION"

        await communicator.disconnect()


@pytest.mark.django_db
class TestSimulateDriverCommand:
    """Test the simulate_driver management command."""

    def test_simulate_driver_happy_path(self):
        """Run simulate_driver on a simple 1-leg ride."""
        from django.core.management import call_command
        from io import StringIO
        from apps.rides.models import Location, RideModeLookup
        
        # Setup
        p_user = User.objects.create(username="p1", phone="09171111111", full_name="P1")
        passenger = Passenger.objects.create(passenger_id=p_user.user_id, user=p_user, home_address="H", gcash_number="09171111111")
        d_user = User.objects.create(username="d1", phone="09181111111", full_name="D1")
        driver = Driver.objects.create(driver_id=d_user.user_id, user=d_user, license_number="L1", accreditation_status="VERIFIED", is_online=True)
        
        mode = RideModeLookup.objects.get(mode_code="CAR")
        origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
        dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
        
        ride = Ride.objects.create(passenger=passenger, driver=driver, status=RideStatus.MATCHED)
        RideLeg.objects.create(ride=ride, leg_no=1, mode_code=mode, origin_location=origin, dest_location=dest, fare=100, status=RideStatus.MATCHED)

        # Run command with minimal steps/interval for speed
        out = StringIO()
        call_command("simulate_driver", str(ride.ride_id), f"--driver-id={driver.driver_id}", "--interval=0.01", "--steps=2", "--dwell=0.01", stdout=out)
        
        output = out.getvalue()
        assert "COMPLETED" in output
        
        ride.refresh_from_db()
        assert ride.status == RideStatus.COMPLETED
        
        leg = ride.legs.get(leg_no=1)
        assert leg.status == RideStatus.COMPLETED
        
        # TripTracking records should exist
        assert TripTracking.objects.filter(ride=ride).count() >= 3  # origin + intermediate + dest

    def test_simulate_driver_with_pakyawan_group(self):
        """Run simulate_driver on a ride with a Pakyawan group."""
        from django.core.management import call_command
        from io import StringIO
        from apps.rides.models import Location, RideModeLookup, PakyawanGroup
        
        # Setup
        p_user = User.objects.create(username="p2", phone="09172222222", full_name="P2")
        passenger = Passenger.objects.create(passenger_id=p_user.user_id, user=p_user, home_address="H", gcash_number="09172222222")
        d_user = User.objects.create(username="d2", phone="09182222222", full_name="D2")
        driver = Driver.objects.create(driver_id=d_user.user_id, user=d_user, license_number="L2", accreditation_status="VERIFIED", is_online=True)
        
        mode = RideModeLookup.objects.get(mode_code="JEEPNEY")  # shared mode
        origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
        dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
        
        ride = Ride.objects.create(passenger=passenger, driver=driver, status=RideStatus.MATCHED, is_pakyawan=True)
        RideLeg.objects.create(ride=ride, leg_no=1, mode_code=mode, origin_location=origin, dest_location=dest, fare=50, status=RideStatus.MATCHED, is_pakyawan=True)
        
        # Create Pakyawan group
        group = PakyawanGroup.objects.create(
            ride=ride, leg_no=1, direction="Northbound EDSA", max_seats=4, matched_seats=2,
            group_status="DISPATCHED"
        )
        
        out = StringIO()
        call_command("simulate_driver", str(ride.ride_id), f"--driver-id={driver.driver_id}", "--interval=0.01", "--steps=2", "--dwell=0.01", stdout=out)
        
        output = out.getvalue()
        assert "COMPLETED" in output
        assert "Pakyawan" in output
        
        group.refresh_from_db()
        assert group.group_status == "COMPLETED"
        assert group.matched_seats == group.max_seats


@pytest.mark.django_db
class TestTripTrackingModel:
    """Basic model tests for TRIP_TRACKING."""

    def test_create_tracking(self):
        from apps.rides.models import Location, RideModeLookup
        
        p_user = User.objects.create(username="p3", phone="09173333333", full_name="P3")
        passenger = Passenger.objects.create(passenger_id=p_user.user_id, user=p_user, home_address="H", gcash_number="09173333333")
        d_user = User.objects.create(username="d3", phone="09183333333", full_name="D3")
        driver = Driver.objects.create(driver_id=d_user.user_id, user=d_user, license_number="L3", accreditation_status="VERIFIED", is_online=True)
        
        ride = Ride.objects.create(passenger=passenger, driver=driver)
        
        tracking = TripTracking.objects.create(
            ride=ride, latitude=14.5995, longitude=120.9842
        )
        
        assert tracking.track_id is not None
        assert tracking.ride == ride
        assert tracking.latitude == 14.5995
        assert tracking.longitude == 120.9842
        assert tracking.recorded_at is not None

    def test_tracking_ordering(self):
        """TRIP_TRACKING.Meta.ordering = ['-recorded_at']"""
        from apps.rides.models import Location, RideModeLookup
        import time
        
        p_user = User.objects.create(username="p4", phone="09174444444", full_name="P4")
        passenger = Passenger.objects.create(passenger_id=p_user.user_id, user=p_user, home_address="H", gcash_number="09174444444")
        d_user = User.objects.create(username="d4", phone="09184444444", full_name="D4")
        driver = Driver.objects.create(driver_id=d_user.user_id, user=d_user, license_number="L4", accreditation_status="VERIFIED", is_online=True)
        
        ride = Ride.objects.create(passenger=passenger, driver=driver)
        
        t1 = TripTracking.objects.create(ride=ride, latitude=14.0, longitude=120.0)
        time.sleep(0.01)
        t2 = TripTracking.objects.create(ride=ride, latitude=14.1, longitude=120.1)
        time.sleep(0.01)
        t3 = TripTracking.objects.create(ride=ride, latitude=14.2, longitude=120.2)
        
        trackings = list(TripTracking.objects.filter(ride=ride))
        assert trackings[0].track_id == t3.track_id  # latest first
        assert trackings[1].track_id == t2.track_id
        assert trackings[2].track_id == t1.track_id
```

---

## 6. Verification Checklist

Run these after implementation:

```bash
# 1. Run all tests (should add ~15 new tests)
cd backend && python -m pytest tests/test_channels_tracking.py -v

# 2. Full suite still passes
python -m pytest --tb=short

# 3. Manual WebSocket test (requires running server)
# Terminal 1: daphne -b 0.0.0.0 -p 8000 config.asgi:application
# Terminal 2: python manage.py simulate_driver <ride_id> --driver-id <driver_uuid>

# 4. Verify TRIP_TRACKING table populated
python manage.py dbshell -c "SELECT COUNT(*) FROM TRIP_TRACKING;"
```

---

## 7. Files Created / Modified

| File | Action |
|------|--------|
| `apps/rides/consumers.py` | **Create** — `TripTrackingConsumer` |
| `apps/rides/routing.py` | **Create** — WebSocket routes |
| `config/asgi.py` | **Modify** — mount Channels router |
| `apps/rides/management/commands/simulate_driver.py` | **Create** — driver simulation command |
| `tests/test_channels_tracking.py` | **Create** — consumer + command tests |

---

## 8. Notes & Gotchas

1. **Redis must be running** — both Channels (DB 0) and cache (DB 1) need it
2. **Daphne** is the ASGI server for production (`pip install daphne`)
3. **In-memory channel layer** for tests — configured in test file fixture
4. **Token auth via query string** — browsers can't set WS headers, so `?token=xxx` is the standard pattern
5. **simulate_driver is async** — uses `asyncio.run()` at the top level; `channel_layer.group_send` is awaited
6. **Pakyawan pickup simulation** — the command updates `PakyawanGroup.matched_seats = max_seats` and `group_status = COMPLETED` when the leg arrives; real app would have a separate pickup waypoint
7. **No migration needed** — `TRIP_TRACKING` already exists from migration `0003`

---

## 9. Related Design Decisions

- **D-63** — UUID stored as `CHAR(32)` (already applied)
- **D-64** — `booking_fee` once per ride (Phase 2)
- **Trip chain status propagation** — Ride status follows the *active* leg; `simulate_driver` updates both
- **Group per leg** — `PakyawanGroup` has `(ride_id, leg_no)` unique constraint (Step 3.07)

---

## 10. Next Steps (Phase 3 Complete)

After Step 3.08:
- **Phase 3 Backend API complete** (12 steps done)
- **Phase 4** — Frontend integration, mobile app, admin dashboard
- Consider: WebSocket load testing, connection recovery, driver offline handling

---

> **Design-first reminder**: If any schema change is needed (e.g., adding `leg_no` to `TRIP_TRACKING` for per-leg tracking), create a **D-numbered design decision** in `consistency_report.md`, update `schema_listing.md`, *then* generate the migration. The current design tracks at ride level only — per-leg tracking would be a new design decision.