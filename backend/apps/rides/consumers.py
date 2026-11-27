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
            "ts": event.get("ts"),
        }))

    async def state_change(self, event):
        """Handler for group_send state broadcasts."""
        await self.send(text_data=json.dumps({
            "type": "state",
            "status": event["status"],
            "leg_no": event.get("leg_no"),
        }))

    async def sos_alert(self, event):
        """Handler for group_send SOS alert broadcasts."""
        await self.send(text_data=json.dumps({
            "type": "sos",
            "alert_id": event["alert_id"],
            "alert_type": event["alert_type"],
            "lat": event["lat"],
            "lng": event["lng"],
            "status": event["status"],
            "triggered_at": event["triggered_at"],
            "raised_by": event["raised_by"],
            "notified_count": event["notified_count"],
        }))

    async def sos_resolved(self, event):
        """Handler for group_send SOS resolved broadcasts."""
        await self.send(text_data=json.dumps({
            "type": "sos_resolved",
            "alert_id": event["alert_id"],
            "status": event["status"],
            "resolved_at": event.get("resolved_at"),
            "response_seconds": event.get("response_seconds"),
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
            ride = Ride.objects.select_related("driver__user", "passenger__user").get(id=ride_id)
        except Ride.DoesNotExist:
            return False

        # Passenger check - Passenger PK is 'user' (db_column="passenger_id")
        if hasattr(user, "passenger_profile"):
            if ride.passenger_id == user.passenger_profile.user_id:
                return True

        # Driver check - Driver PK is 'user' (db_column="driver_id")
        if hasattr(user, "driver_profile"):
            if ride.driver_id == user.driver_profile.user_id:
                return True

        return False

    @database_sync_to_async
    def _is_driver(self, user, ride_id):
        from apps.rides.models import Ride
        from apps.accounts.models import Driver

        if not hasattr(user, "driver_profile"):
            return False

        try:
            ride = Ride.objects.get(id=ride_id)
            return ride.driver_id == user.driver_profile.user_id
        except Ride.DoesNotExist:
            return False

    @database_sync_to_async
    def _get_ride_state(self, ride_id):
        from apps.rides.models import Ride, RideStatus

        try:
            ride = Ride.objects.select_related("driver").get(id=ride_id)
            active_leg = ride.legs.filter(status__in=[RideStatus.DRIVER_EN_ROUTE, RideStatus.ONGOING]).first()
            return {
                "status": ride.status,
                "leg_no": active_leg.leg_no if active_leg else None,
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
        return tracking.recorded_at.isoformat()