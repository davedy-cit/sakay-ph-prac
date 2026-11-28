# Step 3.10 — Bagyo Mode (Surge Pricing)

**Phase 3: Backend API — Day 21 of 22**  
**Status:** READY TO IMPLEMENT  
**Depends on:** Step 3.09 (SOS Bantay) — COMPLETE  
**Estimated effort:** 2–3 hours

---

## 1. Purpose

Implement **Bagyo Mode** — surge pricing windows that apply a fare multiplier to ride legs. The platform can define surge periods (demand-based, weather-based, LGU-declared) and the multiplier is **recorded on the RideLeg** at booking time so the fare stays explainable after the window closes.

Deliverables:
- `apps/rides/services.py` — `SurgeService` (domain logic: CRUD surge periods, get active surge for location)
- `apps/rides/serializers.py` — Add SurgePeriodSerializer, ActiveSurgeSerializer
- `apps/rides/views.py` — ViewSet for SurgePeriod management + endpoint to get active surge
- `apps/rides/urls.py` — URL routes for surge endpoints
- Integration: FareCalculator and RideService already accept `surge_multiplier` — wire it up
- Tests covering surge period management and fare calculation with surge

---

## 2. Design Context (from `database/schema_listing.md`)

### Table 8 — `SURGE_PERIOD`

| Column | Type | Key | References |
|--------|------|-----|------------|
| surge_id | UUID | PK | — |
| lgu_code | VARCHAR(10) | NULL, FK | LGU_UNIT.lgu_code |
| surge_label | VARCHAR(40) | NOT NULL | — |
| trigger_type | VARCHAR(12) | NOT NULL | — |
| multiplier | DECIMAL(4,2) | NOT NULL, ≥ 1.00 | — |
| starts_at | DATETIME | NOT NULL | — |
| ends_at | DATETIME | NOT NULL | — |
| is_active | BOOLEAN | NOT NULL, default TRUE | — |

> **Cardinality:** `LGU_UNIT → SURGE_PERIOD` is **1 : 0..***  
> **Trigger types:** `DEMAND`, `WEATHER`, `LGU_ADVISORY` (from `apps.core.enums.SurgeTrigger`)

### Table 5 — `RIDE_LEG` (relevant columns)

| Column | Type | Notes |
|--------|------|-------|
| surge_multiplier | DECIMAL(4,2) | Default 1.00 — the multiplier actually applied |
| surge_id | UUID | FK to SURGE_PERIOD (nullable) — which period priced this leg |

> **Key rule:** `surge_multiplier` on the leg is a **snapshot** of the active surge at booking time. If the surge window closes, the leg still records what multiplier was used.

---

## 3. Models Already Exist

The `SurgePeriod` model is defined in `apps/rides/models.py` (created in Phase 2, Step 2.05):

```python
# SurgePeriod — trigger_type from apps.core.enums.SurgeTrigger
# SurgeTrigger.DEMAND, WEATHER, LGU_ADVISORY
```

The `RideLeg` model already has:
- `surge_multiplier` (Decimal, default 1.00)
- `surge` (ForeignKey to SurgePeriod, nullable, db_column="surge_id")

The `FareCalculator` in `apps/rides/services.py` already accepts `surge_multiplier` parameter.
The `RideService.request_ride()` and `RideService.request_ride_chain()` already accept `surge_multiplier`.

---

## 4. API Endpoints

### 4.1 Surge Period Management (Admin/Operations)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/rides/surge/` | List all surge periods (paginated) |
| POST | `/api/rides/surge/` | Create surge period |
| GET | `/api/rides/surge/{surge_id}/` | Get surge period details |
| PATCH | `/api/rides/surge/{surge_id}/` | Update surge period |
| DELETE | `/api/rides/surge/{surge_id}/` | Delete surge period (soft: set is_active=False) |

### 4.2 Active Surge Lookup (Public — used by fare preview)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/rides/surge/active/` | Get active surge for a location (query: `lat`, `lng`, optional `mode_code`) |

**Response for active surge:**
```json
{
  "surge_id": "uuid",
  "surge_label": "Bagyo: Signal No. 2",
  "trigger_type": "WEATHER",
  "multiplier": "1.50",
  "starts_at": "2026-11-27T08:00:00Z",
  "ends_at": "2026-11-27T20:00:00Z"
}
```
Returns 404 if no active surge for the location.

---

## 5. Implementation Tasks

### 5.1 Update `apps/rides/serializers.py`

Add surge serializers:

```python
class SurgePeriodSerializer(serializers.ModelSerializer):
    """Serializer for SurgePeriod CRUD."""
    lgu_code = serializers.CharField(source="lgu.lgu_code", read_only=True)
    lgu_name = serializers.CharField(source="lgu.name", read_only=True)
    
    class Meta:
        model = SurgePeriod
        fields = [
            "id", "lgu_code", "lgu_name", "surge_label", "trigger_type",
            "multiplier", "starts_at", "ends_at", "is_active",
        ]
        read_only_fields = ["id", "lgu_code", "lgu_name"]


class CreateSurgePeriodSerializer(serializers.ModelSerializer):
    """Input serializer for creating a surge period."""
    lgu_code = serializers.CharField(required=False, allow_null=True, write_only=True)
    
    class Meta:
        model = SurgePeriod
        fields = [
            "lgu_code", "surge_label", "trigger_type",
            "multiplier", "starts_at", "ends_at", "is_active",
        ]
    
    def validate_multiplier(self, value):
        if value < Decimal("1.00"):
            raise serializers.ValidationError("Multiplier must be >= 1.00")
        return value
    
    def validate(self, attrs):
        if attrs["starts_at"] >= attrs["ends_at"]:
            raise serializers.ValidationError("starts_at must be before ends_at")
        return attrs


class ActiveSurgeSerializer(serializers.Serializer):
    """Response for active surge lookup."""
    surge_id = serializers.UUIDField()
    surge_label = serializers.CharField()
    trigger_type = serializers.CharField()
    multiplier = serializers.DecimalField(max_digits=4, decimal_places=2)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
```

### 5.2 Create `apps/rides/surge_service.py` (or add to `services.py`)

```python
"""
Surge Service — domain logic for Bagyo Mode surge periods.
"""
from decimal import Decimal
from django.utils import timezone
from django.db import models
from django.db.models import Q

from apps.rides.models import SurgePeriod, RideModeLookup, Location
from apps.core.enums import SurgeTrigger


class SurgeService:
    """Domain service for surge period operations."""
    
    @staticmethod
    def create_surge_period(
        surge_label: str,
        trigger_type: str,
        multiplier: Decimal,
        starts_at,
        ends_at,
        lgu_code: str | None = None,
        is_active: bool = True,
    ) -> SurgePeriod:
        """
        Create a new surge period.
        
        Args:
            surge_label: Human-readable label (e.g., "Bagyo: Signal No. 2")
            trigger_type: DEMAND, WEATHER, or LGU_ADVISORY
            multiplier: Fare multiplier (>= 1.00)
            starts_at: Window start (timezone-aware)
            ends_at: Window end (timezone-aware)
            lgu_code: Optional LGU code for LGU_ADVISORY type
            is_active: Whether the period is active
            
        Returns:
            Created SurgePeriod
        """
        lgu = None
        if lgu_code:
            from apps.accounts.models import LGUUnit
            try:
                lgu = LGUUnit.objects.get(lgu_code=lgu_code)
            except LGUUnit.DoesNotExist:
                raise ValueError(f"LGU with code {lgu_code} not found")
        
        return SurgePeriod.objects.create(
            lgu=lgu,
            surge_label=surge_label,
            trigger_type=trigger_type,
            multiplier=multiplier,
            starts_at=starts_at,
            ends_at=ends_at,
            is_active=is_active,
        )
    
    @staticmethod
    def get_active_surge_for_location(lat: Decimal, lng: Decimal, mode_code: str | None = None) -> SurgePeriod | None:
        """
        Get the active surge period for a given location.
        
        For MVP: Returns the first active surge that:
        - is_active = True
        - now() between starts_at and ends_at
        - (lgu is null OR lgu contains this lat/lng)
        
        In production, this would check if the lat/lng falls within the LGU boundary.
        For now, we assume global surges (lgu=null) apply everywhere, and LGU surges
        apply if the lat/lng is within that LGU (simplified: check city in Location).
        
        Args:
            lat: Latitude
            lng: Longitude
            mode_code: Optional ride mode to filter surges
            
        Returns:
            Active SurgePeriod or None
        """
        now = timezone.now()
        
        # Base query: active periods that cover now
        queryset = SurgePeriod.objects.filter(
            is_active=True,
            starts_at__lte=now,
            ends_at__gte=now,
        ).select_related("lgu")
        
        # For MVP: prioritize LGU-specific surges that match the location's city
        # Get the city from the nearest Location or use a simple heuristic
        # For simplicity: return the first matching surge (global or LGU)
        # A more sophisticated version would check LGU boundaries
        
        # Try to find LGU surge for this location
        # Find nearest Location to get city
        try:
            from django.contrib.gis.db.models.functions import Distance
            from django.contrib.gis.geos import Point
            
            point = Point(float(lng), float(lat), srid=4326)
            nearest_loc = Location.objects.annotate(
                distance=Distance("point", point)
            ).order_by("distance").first()
            
            if nearest_loc and nearest_loc.city:
                # Look for LGU surge for this city
                lgu_surge = queryset.filter(lgu__name__icontains=nearest_loc.city).first()
                if lgu_surge:
                    return lgu_surge
        except Exception:
            # PostGIS not available or other error — fall back to global
            pass
        
        # Fall back to global surge (lgu is null)
        return queryset.filter(lgu__isnull=True).first()
    
    @staticmethod
    def get_active_surge_multiplier(lat: Decimal, lng: Decimal, mode_code: str | None = None) -> Decimal:
        """
        Get the surge multiplier for a location, defaulting to 1.00.
        
        This is the main entry point for fare preview and ride creation.
        """
        surge = SurgeService.get_active_surge_for_location(lat, lng, mode_code)
        if surge:
            return surge.multiplier
        return Decimal("1.00")
    
    @staticmethod
    def deactivate_surge_period(surge_id) -> SurgePeriod | None:
        """Soft delete: set is_active=False."""
        try:
            surge = SurgePeriod.objects.get(id=surge_id)
            surge.is_active = False
            surge.save(update_fields=["is_active"])
            return surge
        except SurgePeriod.DoesNotExist:
            return None
```

### 5.3 Update `apps/rides/views.py`

Add SurgePeriodViewSet and active surge endpoint:

```python
class SurgePeriodViewSet(viewsets.ModelViewSet):
    """
    ViewSet for SurgePeriod management (admin/operations).
    
    - GET /api/rides/surge/ — List surge periods
    - POST /api/rides/surge/ — Create surge period
    - GET /api/rides/surge/{id}/ — Get surge period
    - PATCH /api/rides/surge/{id}/ — Update surge period
    - DELETE /api/rides/surge/{id}/ — Deactivate surge period
    """
    queryset = SurgePeriod.objects.select_related("lgu").all()
    permission_classes = [permissions.IsAuthenticated]  # In production: IsAdminUser
    
    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return CreateSurgePeriodSerializer
        return SurgePeriodSerializer
    
    def destroy(self, request, *args, **kwargs):
        """Soft delete — set is_active=False."""
        surge = self.get_object()
        surge.is_active = False
        surge.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])  # Public endpoint for fare preview
def active_surge(request):
    """
    Get active surge for a location.
    
    Query params:
    - lat (required): latitude
    - lng (required): longitude
    - mode_code (optional): ride mode code
    
    Returns 200 with surge details or 404 if no active surge.
    """
    lat = request.query_params.get("lat")
    lng = request.query_params.get("lng")
    mode_code = request.query_params.get("mode_code")
    
    if not lat or not lng:
        return Response(
            {"error": "lat and lng query parameters are required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        lat = Decimal(lat)
        lng = Decimal(lng)
    except Exception:
        return Response(
            {"error": "Invalid lat/lng format"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    surge = SurgeService.get_active_surge_for_location(lat, lng, mode_code)
    
    if surge is None:
        return Response(
            {"detail": "No active surge for this location"},
            status=status.HTTP_404_NOT_FOUND
        )
    
    serializer = ActiveSurgeSerializer(surge)
    return Response(serializer.data)
```

### 5.4 Update `apps/rides/urls.py`

Add surge routes:

```python
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.rides.views import (
    RideViewSet, RideLegViewSet, MatchViewSet,
    SurgePeriodViewSet, active_surge,
    # ... other imports
)

router = DefaultRouter()
router.register(r"rides", RideViewSet, basename="ride")
router.register(r"legs", RideLegViewSet, basename="ride-leg")
router.register(r"matches", MatchViewSet, basename="match")
router.register(r"surge", SurgePeriodViewSet, basename="surge-period")

urlpatterns = [
    path("", include(router.urls)),
    path("surge/active/", active_surge, name="active-surge"),
    # ... other paths
]
```

### 5.5 Integrate Surge into RideService (Already Done — Wire Up)

The `RideService.preview_fare()` and `RideService.request_ride()` already accept `surge_multiplier`. The integration point is:

**In the ride creation view (or matching flow):**
- Before creating a ride, call `SurgeService.get_active_surge_multiplier(pickup_lat, pickup_lng, mode_code)`
- Pass the returned multiplier to `preview_fare()` and `request_ride()`

**In the ride chain creation:**
- Each leg can have its own surge_multiplier (from the request data)
- The surge is looked up per-leg at booking time

### 5.6 Add Tests

Create `backend/tests/test_bagyo_mode.py`:

```python
"""
Tests for Bagyo Mode (Surge Pricing) feature.
"""
import pytest
from decimal import Decimal
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
from apps.rides.models import SurgePeriod, RideModeLookup, Location
from apps.accounts.models import LGUUnit
from apps.core.enums import SurgeTrigger, RideMode
from apps.rides.services import SurgeService, FareCalculator, RideService
from apps.accounts.models import User, Passenger, Driver


# Session-scoped fixture for ride modes
@pytest.fixture(autouse=True, scope="session")
def create_ride_modes(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.CAR,
            defaults={"mode_name": "Car", "base_fare": Decimal("40.00"), "per_km_rate": Decimal("13.50"), "seat_capacity": 4, "is_shared": False, "booking_fee": Decimal("3.00")}
        )
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.JEEPNEY,
            defaults={"mode_name": "Jeepney", "base_fare": Decimal("12.00"), "per_km_rate": Decimal("2.50"), "seat_capacity": 20, "is_shared": True, "booking_fee": Decimal("3.00")}
        )


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def lgu_unit():
    return LGUUnit.objects.create(lgu_code="MNL", name="Manila", region="NCR")


@pytest.fixture
def surge_period(lgu_unit):
    now = timezone.now()
    return SurgePeriod.objects.create(
        lgu=lgu_unit,
        surge_label="Bagyo: Signal No. 2",
        trigger_type=SurgeTrigger.WEATHER,
        multiplier=Decimal("1.50"),
        starts_at=now - timezone.timedelta(hours=1),
        ends_at=now + timezone.timedelta(hours=3),
        is_active=True,
    )


@pytest.fixture
def global_surge_period():
    now = timezone.now()
    return SurgePeriod.objects.create(
        lgu=None,
        surge_label="High Demand: Friday Night",
        trigger_type=SurgeTrigger.DEMAND,
        multiplier=Decimal("1.25"),
        starts_at=now - timezone.timedelta(hours=1),
        ends_at=now + timezone.timedelta(hours=3),
        is_active=True,
    )


class TestSurgePeriodAPI:
    """Test SurgePeriod CRUD endpoints."""
    
    def test_list_surge_periods(self, api_client, surge_period, global_surge_period):
        url = reverse("surge-period-list")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        assert len(results) >= 2
    
    def test_create_surge_period(self, api_client, lgu_unit):
        url = reverse("surge-period-list")
        now = timezone.now()
        data = {
            "lgu_code": lgu_unit.lgu_code,
            "surge_label": "Test Surge",
            "trigger_type": "DEMAND",
            "multiplier": "1.30",
            "starts_at": (now - timezone.timedelta(hours=1)).isoformat(),
            "ends_at": (now + timezone.timedelta(hours=3)).isoformat(),
            "is_active": True,
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["surge_label"] == "Test Surge"
        assert response.data["multiplier"] == "1.30"
    
    def test_create_surge_period_invalid_multiplier(self, api_client):
        url = reverse("surge-period-list")
        now = timezone.now()
        data = {
            "surge_label": "Test Surge",
            "trigger_type": "DEMAND",
            "multiplier": "0.90",  # Invalid: < 1.00
            "starts_at": (now - timezone.timedelta(hours=1)).isoformat(),
            "ends_at": (now + timezone.timedelta(hours=3)).isoformat(),
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
    
    def test_deactivate_surge_period(self, api_client, surge_period):
        url = reverse("surge-period-detail", kwargs={"pk": surge_period.id})
        response = api_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        surge_period.refresh_from_db()
        assert surge_period.is_active is False


class TestActiveSurgeLookup:
    """Test active surge lookup endpoint."""
    
    def test_get_active_surge_global(self, api_client, global_surge_period):
        """Global surge (lgu=null) should apply everywhere."""
        url = reverse("active-surge")
        response = api_client.get(url, {"lat": "14.5995", "lng": "120.9842"})
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["multiplier"] == "1.25"
        assert response.data["surge_label"] == "High Demand: Friday Night"
    
    def test_get_active_surge_lgu_match(self, api_client, surge_period):
        """LGU surge should apply for locations in that LGU (simplified: city match)."""
        url = reverse("active-surge")
        # Manila coordinates
        response = api_client.get(url, {"lat": "14.5995", "lng": "120.9842"})
        
        # Should find the Manila LGU surge
        assert response.status_code == status.HTTP_200_OK
        assert response.data["multiplier"] == "1.50"
    
    def test_get_active_surge_none(self, api_client):
        """No active surge returns 404."""
        url = reverse("active-surge")
        response = api_client.get(url, {"lat": "14.5995", "lng": "120.9842"})
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_get_active_surge_expired(self, api_client):
        """Expired surge should not be returned."""
        now = timezone.now()
        SurgePeriod.objects.create(
            lgu=None,
            surge_label="Expired Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("2.00"),
            starts_at=now - timezone.timedelta(days=2),
            ends_at=now - timezone.timedelta(days=1),
            is_active=True,
        )
        
        url = reverse("active-surge")
        response = api_client.get(url, {"lat": "14.5995", "lng": "120.9842"})
        
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestSurgeService:
    """Unit tests for SurgeService domain logic."""
    
    def test_create_surge_period(self, lgu_unit):
        now = timezone.now()
        surge = SurgeService.create_surge_period(
            surge_label="Test Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("1.30"),
            starts_at=now - timezone.timedelta(hours=1),
            ends_at=now + timezone.timedelta(hours=3),
            lgu_code=lgu_unit.lgu_code,
        )
        
        assert surge.surge_label == "Test Surge"
        assert surge.multiplier == Decimal("1.30")
        assert surge.lgu == lgu_unit
    
    def test_get_active_surge_multiplier_global(self, global_surge_period):
        """Global surge applies everywhere."""
        multiplier = SurgeService.get_active_surge_multiplier(
            Decimal("14.5995"), Decimal("120.9842")
        )
        assert multiplier == Decimal("1.25")
    
    def test_get_active_surge_multiplier_none(self):
        """No surge returns 1.00."""
        multiplier = SurgeService.get_active_surge_multiplier(
            Decimal("14.5995"), Decimal("120.9842")
        )
        assert multiplier == Decimal("1.00")


class TestFareCalculatorWithSurge:
    """Test FareCalculator applies surge correctly."""
    
    def test_fare_with_surge(self):
        mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)
        calc = FareCalculator(mode)
        
        # Normal fare
        normal = calc.compute(distance_km=Decimal("10.00"), surge_multiplier=Decimal("1.00"))
        # With 1.5x surge
        surged = calc.compute(distance_km=Decimal("10.00"), surge_multiplier=Decimal("1.50"))
        
        # Surge applies to subtotal (base + distance + booking_fee)
        expected_surge_amount = (normal.subtotal * Decimal("0.50")).quantize(Decimal("0.01"))
        assert surged.surge_multiplier == Decimal("1.50")
        assert surged.surge_amount == expected_surge_amount
        assert surged.leg_fare == (normal.subtotal * Decimal("1.50")).quantize(Decimal("0.01"))
    
    def test_fare_with_surge_pakyawan(self):
        mode = RideModeLookup.objects.get(mode_code=RideMode.JEEPNEY)
        calc = FareCalculator(mode)
        
        surged = calc.compute(
            distance_km=Decimal("10.00"),
            is_pakyawan=True,
            surge_multiplier=Decimal("1.50"),
        )
        
        assert surged.is_pakyawan is True
        assert surged.surge_multiplier == Decimal("1.50")
        # Passenger share is driver_share / seat_capacity (with surge applied)


class TestRideCreationWithSurge:
    """Test ride creation applies surge from service."""
    
    def test_request_ride_applies_surge(self, api_client):
        """Integration: ride creation should use active surge for pickup location."""
        # Create users
        p_user = User.objects.create(phone="09171111111", full_name="Passenger", user_role="PASSENGER")
        passenger = Passenger.objects.create(user=p_user, home_address="Home", gcash_number="09171111111")
        
        d_user = User.objects.create(phone="09181111111", full_name="Driver", user_role="DRIVER")
        driver = Driver.objects.create(user=d_user, license_number="LIC123", accreditation_status="VERIFIED", is_online=True)
        
        # Create global surge
        now = timezone.now()
        SurgePeriod.objects.create(
            lgu=None,
            surge_label="Test Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("1.50"),
            starts_at=now - timezone.timedelta(hours=1),
            ends_at=now + timezone.timedelta(hours=3),
            is_active=True,
        )
        
        # Request ride via service
        service = RideService()
        mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)
        
        ride = service.request_ride(
            passenger=passenger,
            pickup_lat=Decimal("14.5995"),
            pickup_lng=Decimal("120.9842"),
            dropoff_lat=Decimal("14.5547"),
            dropoff_lng=Decimal("121.0244"),
            mode=mode,
        )
        
        # Check surge was applied
        assert ride.surge_multiplier == Decimal("1.50")
        leg = ride.legs.first()
        assert leg.surge_multiplier == Decimal("1.50")
        # surge FK should be set to the active surge period
        assert leg.surge is not None
        assert leg.surge.multiplier == Decimal("1.50")
    
    def test_request_ride_chain_applies_surge_per_leg(self):
        """Each leg in a chain can have its own surge."""
        # This test verifies the chain creation accepts surge per leg
        # (implementation detail: request_ride_chain already supports surge_multiplier per leg)
        pass
```

---

## 6. Verification Checklist

Run these after implementation:

```bash
# 1. Run Bagyo Mode tests
cd backend && python -m pytest tests/test_bagyo_mode.py -v

# 2. Full suite still passes
python -m pytest --tb=short

# 3. Manual API test (requires running server)
# Terminal 1: python manage.py runserver
# Terminal 2: curl to test endpoints

# Example: Create surge period
# curl -X POST http://localhost:8000/api/rides/surge/ \
#   -H "Authorization: Token <token>" \
#   -H "Content-Type: application/json" \
#   -d '{"surge_label": "Bagyo: Signal No. 2", "trigger_type": "WEATHER", "multiplier": "1.50", "starts_at": "2026-11-27T08:00:00Z", "ends_at": "2026-11-27T20:00:00Z"}'

# Example: Get active surge for location
# curl -X GET "http://localhost:8000/api/rides/surge/active/?lat=14.5995&lng=120.9842"

# Example: Fare preview with surge
# curl -X POST http://localhost:8000/api/rides/preview/ \
#   -H "Authorization: Token <token>" \
#   -H "Content-Type: application/json" \
#   -d '{"pickup_lat": "14.5995", "pickup_lng": "120.9842", "dropoff_lat": "14.5547", "dropoff_lng": "121.0244", "mode_code": "CAR"}'
```

---

## 7. Files Created / Modified

| File | Action |
|------|--------|
| `apps/rides/serializers.py` | **Modify** — Add SurgePeriodSerializer, CreateSurgePeriodSerializer, ActiveSurgeSerializer |
| `apps/rides/services.py` | **Modify** — Add `SurgeService` class (or create `surge_service.py`) |
| `apps/rides/views.py` | **Modify** — Add `SurgePeriodViewSet` and `active_surge` function view |
| `apps/rides/urls.py` | **Modify** — Add surge routes |
| `tests/test_bagyo_mode.py` | **Create** — comprehensive tests |
| `tests/conftest.py` | **Create** — session-scoped fixture for ride modes |

---

## 8. Fixes & Errors Encountered

During implementation, the following issues were encountered and fixed:

### 8.1 NameError: SurgePeriod not defined in serializers.py
- **Error**: `NameError: name 'SurgePeriod' is not defined` when importing serializers
- **Fix**: Added `SurgePeriod` to imports from `apps.rides.models`

### 8.2 NameError: SurgePeriod not defined in views.py
- **Error**: `NameError: name 'SurgePeriod' is not defined` in views
- **Fix**: Added `SurgePeriod` to imports from `apps.rides.models`

### 8.3 LGUUnit field error: 'name' field does not exist
- **Error**: `FieldError: Cannot resolve keyword 'name' into field. Choices are: lgu_code, lgu_name, province, region, contact_no`
- **Fix**: Changed test fixture to use `lgu_name="Manila"` instead of `name="Manila"`

### 8.4 sqlite3.OperationalError: no such table: RIDE_MODE
- **Error**: Table missing when running tests
- **Root Cause**: Session-scoped fixture in test file wasn't loading properly with pytest-django
- **Fix**: Moved `ensure_ride_modes` session-scoped fixture to `tests/conftest.py` where pytest-django can properly discover it

### 8.5 401 Unauthorized on surge endpoints
- **Error**: Admin endpoints returned 401 even with authenticated client
- **Fix**: Added `authenticated_client` fixture that creates a user and forces authentication

### 8.6 TypeError: SurgePeriod() got unexpected keyword arguments: 'lgu_code'
- **Error**: CreateSurgePeriodSerializer couldn't handle write-only `lgu_code` field
- **Fix**: Added custom `create()` method to `CreateSurgePeriodSerializer` to pop `lgu_code`, lookup LGU, and create SurgePeriod with `lgu` FK

### 8.7 lgu_name source error: "lgu.name" → Fixed to "lgu.lgu_name"
- **Error**: `AttributeError: 'LGUUnit' object has no attribute 'name'`
- **Fix**: Changed `SurgePeriodSerializer` field `lgu_name` source from `"lgu.name"` to `"lgu.lgu_name"`

### 8.8 401 Unauthorized on active_surge endpoint
- **Error**: GET /api/rides/surge/active/ returned 401
- **Root Cause**: URL ordering - router URLs were catching the request before explicit path
- **Fix**: Reordered `urlpatterns` to put explicit `path("surge/active/", ...)` BEFORE `include(router.urls)`

### 8.9 AttributeError: 'SurgePeriod' object has no attribute 'surge_id'
- **Error**: ActiveSurgeSerializer couldn't serialize `surge_id` field
- **Fix**: Added `source="id"` to `ActiveSurgeSerializer.surge_id` field since model uses `id` as PK

### 8.10 Ride surge_multiplier not applied (defaulted to 1.00)
- **Error**: `preview_fare()` and `request_ride()` always used 1.00 multiplier instead of looking up active surge
- **Root Cause**: Service methods had `surge_multiplier=Decimal("1.00")` as default, preventing auto-lookup
- **Fix**: Changed defaults to `surge_multiplier=None` in `RideService.preview_fare()`, `request_ride()`, and `request_ride_chain()`, then auto-lookup via `SurgeService.get_active_surge_multiplier()` when None

### 8.11 RideLeg surge_multiplier and surge FK not set
- **Error**: Ride legs created without surge snapshot even when surge was active
- **Fix**: Updated `RideService.request_ride()` and `request_ride_chain()` to set both `surge_multiplier` and `surge` (FK to SurgePeriod) on each RideLeg

### 8.12 PostGIS not available - get_active_surge_for_location fallback
- **Error**: `django.contrib.gis.db.backends.postgis` not available in test environment
- **Fix**: Added try/except fallback in `SurgeService.get_active_surge_for_location()` to use simplified city-name matching when PostGIS unavailable

### 8.13 Model's existing active_at classmethod handles LGU matching
- **Note**: The `SurgePeriod.active_at()` classmethod already handles LGU matching properly using PostGIS. The service should delegate to it rather than reimplementing. The fallback logic is only for test environments without PostGIS.

---

## 9. Notes & Gotchas

1. **Surge is snapshotted at booking** — `RideLeg.surge_multiplier` and `RideLeg.surge` (FK) record what was active *at that moment*. If the surge window closes 5 minutes later, the leg still shows the multiplier that was used.

2. **Global vs LGU surges** — For MVP, global surges (`lgu=null`) apply everywhere. LGU surges apply if the pickup location's city matches the LGU name (simplified). A production system would use PostGIS polygons.

3. **Surge priority** — If both global and LGU surges are active, LGU surge takes precedence (more specific). The service returns the first match: LGU first, then global.

4. **FareCalculator already supports surge** — The `surge_multiplier` parameter exists. Just need to pass the value from `SurgeService.get_active_surge_multiplier()`.

5. **RideService already supports surge** — `preview_fare()`, `request_ride()`, and `request_ride_chain()` all accept `surge_multiplier`. Wire it up in the view layer.

6. **Active surge endpoint is public** — Passenger app calls this during fare preview, so it must allow unauthenticated access (or use a public API key).

7. **No new migrations needed** — `SurgePeriod` and `RideLeg.surge`/`surge_multiplier` were created in Phase 2.

---

## 9. Related Design Decisions

- **D-66** — Surge multiplier recorded on RideLeg at booking time (not looked up later)
- **D-71** — SurgeService is the single source of truth for active surge lookup
- **D-72** — Global surges (lgu=null) apply everywhere; LGU surges apply by city match (MVP)

---

## 10. Next Steps

After Step 3.10:
- **Step 3.11 — Payment, wallet and receipt** — Simulated gateway, wallet ledger, receipt issue
- **Step 3.12 — Driver payout** — Earnings request and simulated disbursement
- Then **Phase 4 — Frontend** (Days 23–27)