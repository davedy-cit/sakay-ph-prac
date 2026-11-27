# Step 3.09 — SOS Bantay

**Phase 3: Backend API — Day 21 of 22**  
**Status:** READY TO IMPLEMENT  
**Depends on:** Step 3.08 (Channels Tracking) — COMPLETE  
**Estimated effort:** 3–4 hours

---

## 1. Purpose

Implement the **SOS Bantay** (emergency alert) feature. When a passenger or driver raises an SOS during a ride:

1. **Alert raised** — Create `SOSAlert` with ride reference, alert type, and **snapshotted position** (lat/lng at trigger moment)
2. **Position snapshotted** — The coordinates are frozen at alert time; they do not update from `TRIP_TRACKING`
3. **Fan-out to trusted contacts** — Create `SOSNotification` rows for each of the passenger's `TrustedContact`s, simulate delivery (update `delivery_status` to `DELIVERED`), and broadcast via Channels if contacts are online

Deliverables:
- `apps/safety/services.py` — `SOSService` (domain logic: raise, resolve, fan-out)
- `apps/safety/views.py` — ViewSets for SOS alerts and trusted contacts
- `apps/safety/serializers.py` — Serializers for SOS models
- `apps/safety/urls.py` — URL routes for safety endpoints
- Tests covering alert creation, trusted contact CRUD, fan-out, and resolution

---

## 2. Design Context (from `database/schema_listing.md`)

### Table 20 — `SOS_ALERT`

| Column | Type | Key | References |
|--------|------|-----|------------|
| alert_id | UUID | PK | — |
| ride_id | UUID | NOT NULL, UNIQUE, FK | RIDE.ride_id |
| raised_by | UUID | NOT NULL, FK | USER.user_id |
| alert_type | VARCHAR(20) | NOT NULL | — |
| alert_lat | DECIMAL(9,6) | NOT NULL | — |
| alert_long | DECIMAL(9,6) | NOT NULL | — |
| status | VARCHAR(12) | NOT NULL | — |
| triggered_at | DATETIME | NOT NULL | — |
| resolved_at | DATETIME | NULL | — |

> **Cardinality:** `RIDE → SOS_ALERT` is **1 : 0..1** — at most one SOS per ride.

### Table 21 — `TRUSTED_CONTACT`

| Column | Type | Key | References |
|--------|------|-----|------------|
| contact_id | UUID | PK | — |
| passenger_id | UUID | NOT NULL, FK | PASSENGER.passenger_id |
| contact_name | VARCHAR(120) | NOT NULL | — |
| contact_mobile | VARCHAR(15) | NOT NULL | — |
| relationship | VARCHAR(30) | — | — |

> **Cardinality:** `PASSENGER → TRUSTED_CONTACT` is **1 : 0..***  
> **Unique:** `(passenger_id, contact_mobile)` — same number twice is a mistake.

### Table 22 — `SOS_NOTIFICATION`

| Column | Type | Key | References |
|--------|------|-----|------------|
| alert_id | UUID | FK | SOS_ALERT.alert_id |
| contact_id | UUID | FK | TRUSTED_CONTACT.contact_id |
| notified_at | DATETIME | NOT NULL | — |
| delivery_status | VARCHAR(12) | NOT NULL | — |

> **Cardinality:** `SOS_ALERT → SOS_NOTIFICATION` is **1 : 0..***  
> **Unique:** `(alert_id, contact_id)` — one notification per contact per alert.

---

## 3. Models Already Exist

The models are defined in `apps/safety/models.py` (created in Phase 2, Step 2.07):

```python
# SOSAlert — status choices from apps.core.enums.SOSStatus
# SOSStatus.TRIGGERED, NOTIFIED, RESPONDING, RESOLVED, FALSE_ALARM

# TrustedContact — passenger FK, unique (passenger, contact_mobile)

# SOSNotification — delivery_status from apps.core.enums.DeliveryStatus
# DeliveryStatus.SENT, DELIVERED, FAILED
```

**Key model methods already present:**
- `SOSAlert.is_open` — True while status in {TRIGGERED, NOTIFIED, RESPONDING}
- `SOSAlert.notified_count` — Count of DELIVERED notifications
- `SOSAlert.coordinates` — (lat, lng) as floats for Leaflet
- `SOSNotification.mark_delivered()` — Update delivery_status to DELIVERED

---

## 4. API Endpoints

### 4.1 SOS Alerts

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/safety/sos/` | Raise SOS alert (requires ride_id, alert_type, lat, lng) |
| GET | `/api/safety/sos/{alert_id}/` | Get alert details with notifications |
| POST | `/api/safety/sos/{alert_id}/resolve/` | Resolve alert (status → RESOLVED, resolved_at = now) |
| GET | `/api/safety/sos/ride/{ride_id}/` | Get active SOS for a ride (if any) |

### 4.2 Trusted Contacts (passenger-scoped)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/safety/trusted-contacts/` | List passenger's trusted contacts |
| POST | `/api/safety/trusted-contacts/` | Add trusted contact |
| GET | `/api/safety/trusted-contacts/{contact_id}/` | Get contact details |
| PATCH | `/api/safety/trusted-contacts/{contact_id}/` | Update contact |
| DELETE | `/api/safety/trusted-contacts/{contact_id}/` | Delete contact |

---

## 5. Implementation Tasks

### 5.1 Create `apps/safety/serializers.py`

```python
"""
Serializers for SOS Bantay feature.
"""
from rest_framework import serializers
from apps.safety.models import SOSAlert, TrustedContact, SOSNotification
from apps.rides.models import Ride
from apps.accounts.models import Passenger


class SOSNotificationSerializer(serializers.ModelSerializer):
    """Nested serializer for notifications within an alert."""
    contact_name = serializers.CharField(source="contact.contact_name", read_only=True)
    contact_mobile = serializers.CharField(source="contact.contact_mobile", read_only=True)
    relationship = serializers.CharField(source="contact.relationship", read_only=True)

    class Meta:
        model = SOSNotification
        fields = [
            "id", "contact_name", "contact_mobile", "relationship",
            "notified_at", "delivery_status",
        ]
        read_only_fields = fields


class SOSAlertSerializer(serializers.ModelSerializer):
    """Serializer for SOS alert with nested notifications."""
    raised_by_name = serializers.CharField(source="raised_by.full_name", read_only=True)
    raised_by_role = serializers.CharField(source="raised_by.user_role", read_only=True)
    ride_id = serializers.UUIDField(source="ride.id", read_only=True)
    notifications = SOSNotificationSerializer(many=True, read_only=True)
    coordinates = serializers.SerializerMethodField()
    is_open = serializers.BooleanField(read_only=True)
    notified_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = SOSAlert
        fields = [
            "id", "ride_id", "raised_by", "raised_by_name", "raised_by_role",
            "alert_type", "alert_lat", "alert_long", "coordinates",
            "status", "triggered_at", "resolved_at",
            "is_open", "notified_count", "notifications",
        ]
        read_only_fields = [
            "id", "ride_id", "raised_by", "raised_by_name", "raised_by_role",
            "triggered_at", "resolved_at", "is_open", "notified_count", "notifications",
        ]

    def get_coordinates(self, obj):
        return obj.coordinates


class RaiseSOSAlertSerializer(serializers.Serializer):
    """Input serializer for raising an SOS alert."""
    ride_id = serializers.UUIDField()
    alert_type = serializers.CharField(max_length=20)  # e.g., "accident", "harassment", "breakdown"
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)

    def validate_ride_id(self, value):
        """Ensure ride exists and user is a participant."""
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required")
        
        try:
            ride = Ride.objects.select_related("driver__user", "passenger__user").get(id=value)
        except Ride.DoesNotExist:
            raise serializers.ValidationError("Ride not found")
        
        # User must be driver or passenger of this ride
        user = request.user
        is_participant = False
        if hasattr(user, "passenger_profile") and ride.passenger_id == user.passenger_profile.user_id:
            is_participant = True
        if hasattr(user, "driver_profile") and ride.driver_id == user.driver_profile.user_id:
            is_participant = True
        
        if not is_participant:
            raise serializers.ValidationError("You are not a participant of this ride")
        
        # Check if SOS already exists for this ride
        if hasattr(ride, "sos_alert"):
            raise serializers.ValidationError("SOS alert already exists for this ride")
        
        self.context["ride"] = ride
        return value

    def validate(self, attrs):
        """Validate coordinates are in valid range."""
        lat = attrs["latitude"]
        lng = attrs["longitude"]
        if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            raise serializers.ValidationError("Invalid coordinates: lat must be [-90,90], lng must be [-180,180]")
        return attrs


class TrustedContactSerializer(serializers.ModelSerializer):
    """Serializer for trusted contacts."""
    passenger = serializers.PrimaryKeyRelatedField(queryset=Passenger.objects.all(), write_only=True)

    class Meta:
        model = TrustedContact
        fields = ["id", "passenger", "contact_name", "contact_mobile", "relationship"]
        read_only_fields = ["id"]
        extra_kwargs = {
            "contact_mobile": {"max_length": 15},
        }

    def validate(self, attrs):
        # Ensure the passenger belongs to the requesting user
        request = self.context.get("request")
        passenger = attrs.get("passenger")
        if request and request.user.is_authenticated:
            if not hasattr(request.user, "passenger_profile") or request.user.passenger_profile.user_id != passenger.user_id:
                raise serializers.ValidationError("You can only manage your own trusted contacts")
        return attrs


class ResolveSOSAlertSerializer(serializers.Serializer):
    """Empty serializer for resolve action (just needs authentication)."""
    pass
```

---

### 5.2 Create `apps/safety/services.py`

```python
"""
SOS Service — domain logic for SOS Bantay feature.

Encapsulates:
- Raising an alert with position snapshot
- Fan-out to trusted contacts (simulated delivery)
- Resolution lifecycle
"""
import logging
from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from apps.safety.models import SOSAlert, TrustedContact, SOSNotification
from apps.core.enums import SOSStatus, DeliveryStatus
from apps.rides.models import Ride
from apps.accounts.models import User

logger = logging.getLogger(__name__)


class SOSService:
    """Domain service for SOS alert operations."""

    @staticmethod
    def raise_alert(raised_by: User, ride: Ride, alert_type: str, lat: Decimal, lng: Decimal) -> SOSAlert:
        """
        Create SOS alert, snapshot position, fan-out to trusted contacts.
        
        Args:
            raised_by: User raising the alert (passenger or driver)
            ride: Ride the alert is associated with
            alert_type: Free text, e.g., "accident", "harassment", "breakdown"
            lat: Latitude at moment of alert (snapped from TRIP_TRACKING or GPS)
            lng: Longitude at moment of alert
            
        Returns:
            Created SOSAlert with notifications fan-out initiated.
        """
        # Create the alert — position is SNAPSHOTTED here, not read from TRIP_TRACKING later
        with transaction.atomic():
            alert = SOSAlert.objects.create(
                ride=ride,
                raised_by=raised_by,
                alert_type=alert_type,
                alert_lat=lat,
                alert_long=lng,
                status=SOSStatus.TRIGGERED,
            )
            
            # Fan-out to trusted contacts (only passenger's contacts)
            passenger = ride.passenger
            contacts = TrustedContact.objects.filter(passenger=passenger)
            
            for contact in contacts:
                notification = SOSNotification.objects.create(
                    alert=alert,
                    contact=contact,
                    delivery_status=DeliveryStatus.SENT,
                )
                # Simulate delivery — in real app this would call SMS gateway
                # Here we just mark as DELIVERED immediately for demo
                notification.mark_delivered()
            
            # Update alert status to NOTIFIED (contacts have been notified)
            if contacts.exists():
                alert.status = SOSStatus.NOTIFIED
                alert.save(update_fields=["status"])
            
            logger.info(f"SOS alert {alert.id} raised for ride {ride.id} by {raised_by.full_name} ({alert_type})")
            
            # Broadcast via Channels to ride group (driver + passenger)
            SOSService._broadcast_sos(alert)
            
            return alert

    @staticmethod
    def _broadcast_sos(alert: SOSAlert) -> None:
        """Broadcast SOS alert to ride WebSocket group."""
        try:
            channel_layer = get_channel_layer()
            group_name = f"ride_{alert.ride_id}"
            
            async_to_sync(channel_layer.group_send)(group_name, {
                "type": "sos_alert",
                "alert_id": str(alert.id),
                "alert_type": alert.alert_type,
                "lat": float(alert.alert_lat),
                "lng": float(alert.alert_long),
                "status": alert.status,
                "triggered_at": alert.triggered_at.isoformat(),
                "raised_by": str(alert.raised_by_id),
                "notified_count": alert.notified_count,
            })
        except Exception as e:
            # Channels may not be configured in all environments (e.g., tests)
            logger.warning(f"Could not broadcast SOS via Channels: {e}")

    @staticmethod
    def resolve_alert(alert: SOSAlert, resolved_by: User) -> SOSAlert:
        """
        Resolve an SOS alert.
        
        Args:
            alert: SOSAlert to resolve
            resolved_by: User resolving the alert (should be passenger or driver of ride)
            
        Returns:
            Updated SOSAlert with status RESOLVED.
        """
        if not alert.is_open:
            raise ValueError(f"Alert {alert.id} is not open (status: {alert.status})")
        
        # Verify user is participant of the ride
        ride = alert.ride
        is_participant = False
        if hasattr(resolved_by, "passenger_profile") and ride.passenger_id == resolved_by.passenger_profile.user_id:
            is_participant = True
        if hasattr(resolved_by, "driver_profile") and ride.driver_id == resolved_by.driver_profile.user_id:
            is_participant = True
        
        if not is_participant:
            raise PermissionError("Only ride participants can resolve the alert")
        
        with transaction.atomic():
            alert.status = SOSStatus.RESOLVED
            alert.resolved_at = timezone.now()
            alert.save(update_fields=["status", "resolved_at"])
            
            logger.info(f"SOS alert {alert.id} resolved by {resolved_by.full_name} after {alert.response_seconds}s")
            
            # Broadcast resolution
            SOSService._broadcast_sos_resolution(alert)
            
            return alert

    @staticmethod
    def _broadcast_sos_resolution(alert: SOSAlert) -> None:
        """Broadcast SOS resolution to ride WebSocket group."""
        try:
            channel_layer = get_channel_layer()
            group_name = f"ride_{alert.ride_id}"
            
            async_to_sync(channel_layer.group_send)(group_name, {
                "type": "sos_resolved",
                "alert_id": str(alert.id),
                "status": alert.status,
                "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
                "response_seconds": alert.response_seconds,
            })
        except Exception as e:
            logger.warning(f"Could not broadcast SOS resolution via Channels: {e}")

    @staticmethod
    def get_active_alert_for_ride(ride: Ride) -> SOSAlert | None:
        """Get the active SOS alert for a ride, if any."""
        try:
            alert = ride.sos_alert
            if alert.is_open:
                return alert
        except SOSAlert.DoesNotExist:
            pass
        return None
```

---

### 5.3 Create `apps/safety/views.py`

```python
"""
Views for SOS Bantay feature.
"""
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, NotFound

from apps.safety.models import SOSAlert, TrustedContact
from apps.safety.serializers import (
    SOSAlertSerializer,
    RaiseSOSAlertSerializer,
    TrustedContactSerializer,
    ResolveSOSAlertSerializer,
)
from apps.safety.services import SOSService
from apps.rides.models import Ride
from apps.accounts.models import Passenger


class IsParticipantOfRide(permissions.BasePermission):
    """Permission: user must be driver or passenger of the ride."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        ride = obj.ride if isinstance(obj, SOSAlert) else obj
        
        if hasattr(user, "passenger_profile") and ride.passenger_id == user.passenger_profile.user_id:
            return True
        if hasattr(user, "driver_profile") and ride.driver_id == user.driver_profile.user_id:
            return True
        return False


class SOSAlertViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for SOS alerts.
    
    - POST /api/safety/sos/ — Raise alert (create)
    - GET /api/safety/sos/{id}/ — Get alert details
    - POST /api/safety/sos/{id}/resolve/ — Resolve alert
    - GET /api/safety/sos/ride/{ride_id}/ — Get active alert for ride
    """
    serializer_class = SOSAlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = SOSAlert.objects.select_related("ride", "raised_by").prefetch_related("notifications__contact")

    def get_queryset(self):
        user = self.request.user
        # Users can only see alerts for rides they participate in
        if hasattr(user, "passenger_profile"):
            return self.queryset.filter(ride__passenger__user_id=user.passenger_profile.user_id)
        elif hasattr(user, "driver_profile"):
            return self.queryset.filter(ride__driver__user_id=user.driver_profile.user_id)
        return self.queryset.none()

    def create(self, request, *args, **kwargs):
        """Raise an SOS alert."""
        serializer = RaiseSOSAlertSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        
        ride = serializer.context["ride"]
        alert = SOSService.raise_alert(
            raised_by=request.user,
            ride=ride,
            alert_type=serializer.validated_data["alert_type"],
            lat=serializer.validated_data["latitude"],
            lng=serializer.validated_data["longitude"],
        )
        
        output_serializer = SOSAlertSerializer(alert, context={"request": request})
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated, IsParticipantOfRide])
    def resolve(self, request, pk=None):
        """Resolve an SOS alert."""
        alert = self.get_object()
        serializer = ResolveSOSAlertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            alert = SOSService.resolve_alert(alert, request.user)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except PermissionError as e:
            raise PermissionDenied(str(e))
        
        output_serializer = SOSAlertSerializer(alert, context={"request": request})
        return Response(output_serializer.data)

    @action(detail=False, methods=["get"], url_path="ride/(?P<ride_id>[^/.]+)")
    def by_ride(self, request, ride_id=None):
        """Get active SOS alert for a ride."""
        try:
            ride = Ride.objects.get(id=ride_id)
        except Ride.DoesNotExist:
            raise NotFound("Ride not found")
        
        # Check permission
        user = request.user
        is_participant = False
        if hasattr(user, "passenger_profile") and ride.passenger_id == user.passenger_profile.user_id:
            is_participant = True
        if hasattr(user, "driver_profile") and ride.driver_id == user.driver_profile.user_id:
            is_participant = True
        
        if not is_participant:
            raise PermissionDenied("You are not a participant of this ride")
        
        alert = SOSService.get_active_alert_for_ride(ride)
        if alert is None:
            return Response({"detail": "No active SOS alert for this ride"}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = SOSAlertSerializer(alert, context={"request": request})
        return Response(serializer.data)


class TrustedContactViewSet(viewsets.ModelViewSet):
    """
    ViewSet for trusted contacts (passenger-scoped).
    
    - GET /api/safety/trusted-contacts/ — List my contacts
    - POST /api/safety/trusted-contacts/ — Add contact
    - GET /api/safety/trusted-contacts/{id}/ — Get contact
    - PATCH /api/safety/trusted-contacts/{id}/ — Update contact
    - DELETE /api/safety/trusted-contacts/{id}/ — Delete contact
    """
    serializer_class = TrustedContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "passenger_profile"):
            return TrustedContact.objects.filter(passenger__user_id=user.passenger_profile.user_id)
        return TrustedContact.objects.none()

    def perform_create(self, serializer):
        # Associate with current user's passenger profile
        passenger = self.request.user.passenger_profile
        serializer.save(passenger=passenger)
```

---

### 5.4 Create `apps/safety/urls.py`

```python
"""
URL routes for safety app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.safety.views import SOSAlertViewSet, TrustedContactViewSet

router = DefaultRouter()
router.register(r"sos", SOSAlertViewSet, basename="sos-alert")
router.register(r"trusted-contacts", TrustedContactViewSet, basename="trusted-contact")

urlpatterns = [
    path("", include(router.urls)),
]
```

---

### 5.5 Register URLs in Root `config/urls.py`

Add to `config/urls.py`:

```python
# Add to urlpatterns:
path("api/safety/", include("apps.safety.urls")),
```

---

### 5.6 Update `apps/safety/apps.py` (if needed)

Ensure the app is ready:

```python
# apps/safety/apps.py
from django.apps import AppConfig

class SafetyConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.safety"
    verbose_name = "Safety & SOS"
```

---

### 5.7 Add Tests

Create `backend/tests/test_sos_bantay.py`:

```python
"""
Tests for SOS Bantay feature.
"""
import pytest
from decimal import Decimal
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from apps.safety.models import SOSAlert, TrustedContact, SOSNotification
from apps.rides.models import Ride, RideStatus, RideLeg, Location, RideModeLookup
from apps.accounts.models import User, Passenger, Driver
from apps.core.enums import UserRole, SOSStatus, DeliveryStatus, RideMode


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def ride_with_participants():
    """Create a ride with passenger and driver."""
    # Passenger
    p_user = User.objects.create(
        phone="09171234567", full_name="Passenger One", user_role=UserRole.PASSENGER
    )
    passenger = Passenger.objects.create(
        user=p_user, home_address="Home", gcash_number="09171234567"
    )

    # Driver
    d_user = User.objects.create(
        phone="09181234567", full_name="Driver One", user_role=UserRole.DRIVER
    )
    driver = Driver.objects.create(
        user=d_user, license_number="LIC123", accreditation_status="VERIFIED", is_online=True
    )

    # Locations and mode
    origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
    dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
    mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)

    # Ride
    ride = Ride.objects.create(
        passenger=passenger, driver=driver, status=RideStatus.ONGOING,
        mode=mode, pickup_location=origin, dropoff_location=dest
    )
    RideLeg.objects.create(
        ride=ride, leg_no=1, mode=mode, origin_location=origin, dest_location=dest,
        fare=100.00, status=RideStatus.ONGOING
    )

    return ride, passenger, driver, p_user, d_user


@pytest.fixture
def ride_with_trusted_contacts(ride_with_participants):
    """Create a ride where passenger has trusted contacts."""
    ride, passenger, driver, p_user, d_user = ride_with_participants
    
    # Add trusted contacts for passenger
    contact1 = TrustedContact.objects.create(
        passenger=passenger, contact_name="Mom", contact_mobile="09191234567", relationship="Mother"
    )
    contact2 = TrustedContact.objects.create(
        passenger=passenger, contact_name="Dad", contact_mobile="09192345678", relationship="Father"
    )
    
    return ride, passenger, driver, p_user, d_user, [contact1, contact2]


class TestSOSAlertAPI:
    """Test SOS alert endpoints."""

    def test_raise_sos_as_passenger(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)
        
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["alert_type"] == "accident"
        assert response.data["status"] == SOSStatus.NOTIFIED  # Fan-out happened
        assert response.data["ride_id"] == str(ride.id)
        assert response.data["raised_by"] == str(p_user.id)
        assert "notifications" in response.data
        
        # Verify alert in DB
        alert = SOSAlert.objects.get(ride=ride)
        assert alert.alert_type == "accident"
        assert alert.alert_lat == Decimal("14.5995")
        assert alert.alert_long == Decimal("120.9842")

    def test_raise_sos_as_driver(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=d_user)
        
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "breakdown",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["alert_type"] == "breakdown"
        assert response.data["raised_by"] == str(d_user.id)

    def test_raise_sos_unauthorized_user(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        
        # Create unrelated user
        other_user = User.objects.create(phone="09991234567", full_name="Other")
        api_client.force_authenticate(user=other_user)
        
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "not a participant" in str(response.data).lower()

    def test_raise_sos_duplicate_for_ride(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)
        
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        # First raise
        response1 = api_client.post(url, data, format="json")
        assert response1.status_code == status.HTTP_201_CREATED
        
        # Second raise should fail
        response2 = api_client.post(url, data, format="json")
        assert response2.status_code == status.HTTP_400_BAD_REQUEST
        assert "already exists" in str(response2.data).lower()

    def test_raise_sos_invalid_coordinates(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)
        
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "100",  # Invalid
            "longitude": "200",  # Invalid
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "invalid coordinates" in str(response.data).lower()

    def test_get_sos_alert_detail(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)
        
        # First raise an alert
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "harassment",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        api_client.post(url, data, format="json")
        
        # Get alert detail
        alert = SOSAlert.objects.get(ride=ride)
        detail_url = reverse("sos-alert-detail", kwargs={"pk": alert.id})
        response = api_client.get(detail_url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["alert_type"] == "harassment"
        assert len(response.data["notifications"]) == 2
        assert response.data["notified_count"] == 2
        
        # Check notification structure
        for notif in response.data["notifications"]:
            assert "contact_name" in notif
            assert "contact_mobile" in notif
            assert "delivery_status" in notif
            assert notif["delivery_status"] == DeliveryStatus.DELIVERED

    def test_resolve_sos_alert(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)
        
        # Raise alert
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        api_client.post(url, data, format="json")
        
        alert = SOSAlert.objects.get(ride=ride)
        assert alert.is_open is True
        
        # Resolve as passenger
        resolve_url = reverse("sos-alert-resolve", kwargs={"pk": alert.id})
        response = api_client.post(resolve_url, {}, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == SOSStatus.RESOLVED
        assert response.data["resolved_at"] is not None
        assert response.data["response_seconds"] is not None
        
        # Verify in DB
        alert.refresh_from_db()
        assert alert.status == SOSStatus.RESOLVED
        assert alert.resolved_at is not None

    def test_resolve_sos_by_driver(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        
        # Raise as passenger
        api_client.force_authenticate(user=p_user)
        url = reverse("sos-alert-list")
        data = {"ride_id": str(ride.id), "alert_type": "accident", "latitude": "14.5995", "longitude": "120.9842"}
        api_client.post(url, data, format="json")
        
        alert = SOSAlert.objects.get(ride=ride)
        
        # Resolve as driver
        api_client.force_authenticate(user=d_user)
        resolve_url = reverse("sos-alert-resolve", kwargs={"pk": alert.id})
        response = api_client.post(resolve_url, {}, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == SOSStatus.RESOLVED

    def test_resolve_sos_unauthorized(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        
        # Raise as passenger
        api_client.force_authenticate(user=p_user)
        url = reverse("sos-alert-list")
        data = {"ride_id": str(ride.id), "alert_type": "accident", "latitude": "14.5995", "longitude": "120.9842"}
        api_client.post(url, data, format="json")
        
        alert = SOSAlert.objects.get(ride=ride)
        
        # Try to resolve as unrelated user
        other_user = User.objects.create(phone="09991234567", full_name="Other")
        api_client.force_authenticate(user=other_user)
        resolve_url = reverse("sos-alert-resolve", kwargs={"pk": alert.id})
        response = api_client.post(resolve_url, {}, format="json")
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_active_sos_for_ride(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)
        
        # Raise alert
        url = reverse("sos-alert-list")
        data = {"ride_id": str(ride.id), "alert_type": "accident", "latitude": "14.5995", "longitude": "120.9842"}
        api_client.post(url, data, format="json")
        
        # Get by ride
        by_ride_url = reverse("sos-alert-by-ride", kwargs={"ride_id": ride.id})
        response = api_client.get(by_ride_url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["alert_type"] == "accident"

    def test_get_active_sos_for_ride_none(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)
        
        by_ride_url = reverse("sos-alert-by-ride", kwargs={"ride_id": ride.id})
        response = api_client.get(by_ride_url)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestTrustedContactAPI:
    """Test trusted contact CRUD endpoints."""

    def test_list_trusted_contacts(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)
        
        url = reverse("trusted-contact-list")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2
        names = {c["contact_name"] for c in response.data}
        assert names == {"Mom", "Dad"}

    def test_create_trusted_contact(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)
        
        url = reverse("trusted-contact-list")
        data = {
            "contact_name": "Sister",
            "contact_mobile": "09193456789",
            "relationship": "Sister",
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["contact_name"] == "Sister"
        assert response.data["contact_mobile"] == "09193456789"
        
        # Verify in DB
        contact = TrustedContact.objects.get(contact_mobile="09193456789")
        assert contact.passenger == passenger

    def test_create_trusted_contact_duplicate_mobile(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)
        
        url = reverse("trusted-contact-list")
        data = {
            "contact_name": "Mom Again",
            "contact_mobile": "09191234567",  # Already exists
            "relationship": "Mother",
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_update_trusted_contact(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)
        
        contact = contacts[0]
        url = reverse("trusted-contact-detail", kwargs={"pk": contact.id})
        data = {"contact_name": "Mom Updated", "relationship": "Mom"}
        response = api_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["contact_name"] == "Mom Updated"
        
        contact.refresh_from_db()
        assert contact.contact_name == "Mom Updated"

    def test_delete_trusted_contact(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)
        
        contact = contacts[0]
        url = reverse("trusted-contact-detail", kwargs={"pk": contact.id})
        response = api_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert TrustedContact.objects.filter(id=contact.id).count() == 0

    def test_trusted_contact_isolation(self, api_client, ride_with_participants):
        """Passengers cannot see each other's contacts."""
        ride, passenger, driver, p_user, d_user = ride_with_participants
        
        # Create another passenger with contacts
        other_p_user = User.objects.create(phone="09179999999", full_name="Other Passenger", user_role=UserRole.PASSENGER)
        other_passenger = Passenger.objects.create(user=other_p_user, home_address="H", gcash_number="09179999999")
        TrustedContact.objects.create(passenger=other_passenger, contact_name="Friend", contact_mobile="09198888888")
        
        # Auth as first passenger
        api_client.force_authenticate(user=p_user)
        url = reverse("trusted-contact-list")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 0  # No contacts for this passenger yet


class TestSOSService:
    """Unit tests for SOSService domain logic."""

    def test_raise_alert_creates_notifications(self, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        
        alert = SOSService.raise_alert(
            raised_by=p_user,
            ride=ride,
            alert_type="accident",
            lat=Decimal("14.5995"),
            lng=Decimal("120.9842"),
        )
        
        assert alert.status == SOSStatus.NOTIFIED
        assert alert.notified_count == 2
        
        notifications = SOSNotification.objects.filter(alert=alert)
        assert notifications.count() == 2
        for n in notifications:
            assert n.delivery_status == DeliveryStatus.DELIVERED

    def test_raise_alert_no_contacts(self, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        
        alert = SOSService.raise_alert(
            raised_by=p_user,
            ride=ride,
            alert_type="breakdown",
            lat=Decimal("14.5995"),
            lng=Decimal("120.9842"),
        )
        
        assert alert.status == SOSStatus.TRIGGERED  # No contacts → stays TRIGGERED
        assert alert.notified_count == 0

    def test_resolve_alert(self, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        
        alert = SOSService.raise_alert(p_user, ride, "accident", Decimal("14.5995"), Decimal("120.9842"))
        assert alert.is_open is True
        
        resolved = SOSService.resolve_alert(alert, p_user)
        
        assert resolved.status == SOSStatus.RESOLVED
        assert resolved.resolved_at is not None
        assert resolved.response_seconds is not None
        assert resolved.is_open is False

    def test_resolve_alert_not_participant(self, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        
        alert = SOSService.raise_alert(p_user, ride, "accident", Decimal("14.5995"), Decimal("120.9842"))
        
        other_user = User.objects.create(phone="09991234567", full_name="Other")
        
        with pytest.raises(PermissionError):
            SOSService.resolve_alert(alert, other_user)

    def test_get_active_alert_for_ride(self, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        
        # No alert initially
        assert SOSService.get_active_alert_for_ride(ride) is None
        
        # Raise alert
        alert = SOSService.raise_alert(p_user, ride, "accident", Decimal("14.5995"), Decimal("120.9842"))
        assert SOSService.get_active_alert_for_ride(ride) == alert
        
        # Resolve alert
        SOSService.resolve_alert(alert, p_user)
        assert SOSService.get_active_alert_for_ride(ride) is None  # Resolved = not open
```

---

## 6. Verification Checklist

Run these after implementation:

```bash
# 1. Run SOS tests
cd backend && python -m pytest tests/test_sos_bantay.py -v

# 2. Full suite still passes
python -m pytest --tb=short

# 3. Manual API test (requires running server)
# Terminal 1: python manage.py runserver
# Terminal 2: curl to test endpoints

# Example: Raise SOS
# curl -X POST http://localhost:8000/api/safety/sos/ \
#   -H "Authorization: Token <token>" \
#   -H "Content-Type: application/json" \
#   -d '{"ride_id": "<ride_uuid>", "alert_type": "accident", "latitude": "14.5995", "longitude": "120.9842"}'

# Example: List trusted contacts
# curl -X GET http://localhost:8000/api/safety/trusted-contacts/ \
#   -H "Authorization: Token <token>"
```

---

## 7. Files Created / Modified

| File | Action |
|------|--------|
| `apps/safety/serializers.py` | **Create** — SOS & trusted contact serializers |
| `apps/safety/services.py` | **Create** — `SOSService` domain logic |
| `apps/safety/views.py` | **Create** — ViewSets for SOS alerts & trusted contacts |
| `apps/safety/urls.py` | **Create** — URL routes |
| `config/urls.py` | **Modify** — include safety URLs |
| `tests/test_sos_bantay.py` | **Create** — comprehensive tests |

---

## 8. Notes & Gotchas

1. **Position is snapshotted at trigger time** — `alert_lat`/`alert_long` come from the request (driver's current GPS or last `TRIP_TRACKING` point), NOT from reading `TRIP_TRACKING` later. This is evidence preservation.

2. **Fan-out is simulated** — `SOSNotification.mark_delivered()` is called immediately. In production, this would be an async task calling an SMS gateway. The model supports `delivery_status` = `SENT` → `DELIVERED`/`FAILED`.

3. **Only passenger's trusted contacts are notified** — The driver doesn't have trusted contacts in this schema. If driver raises SOS, passenger's contacts still get notified.

4. **One SOS per ride** — Enforced by unique constraint on `ride_id` in `SOS_ALERT` and validated in serializer.

5. **Channels broadcast** — `SOSService._broadcast_sos()` sends to `ride_{ride_id}` group so connected WebSocket clients (driver + passenger) receive real-time SOS notification. Consumer needs a `sos_alert` handler.

6. **Consumer update needed** — `TripTrackingConsumer` should handle `sos_alert` and `sos_resolved` message types to push to WebSocket clients.

7. **No migration needed** — All tables created in Phase 2 migrations.

---

## 9. Related Design Decisions

- **D-67** — SOS position snapshotted at trigger (not live from TRIP_TRACKING)
- **D-68** — Trusted contacts belong to passenger only (not driver)
- **D-69** — Simulated delivery: `mark_delivered()` called synchronously in fan-out loop
- **D-70** — One SOS per ride (unique constraint on ride_id)

---

## 10. Next Steps

After Step 3.09:
- **Step 3.10 — Bagyo Mode** — Surge windows; multiplier applied to leg and recorded on it
- **Step 3.11 — Payment, wallet and receipt** — Simulated gateway, wallet ledger, receipt issue
- **Step 3.12 — Driver payout** — Earnings request and simulated disbursement
- Then **Phase 4 — Frontend** (Days 23–27)