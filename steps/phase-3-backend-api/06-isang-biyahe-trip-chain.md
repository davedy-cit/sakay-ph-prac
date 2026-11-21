# Step 3.06 — Isang Biyahe Trip Chain

| | |
|---|---|
| **Goal** | Extend `RideService` to support multi-leg ("trip chain") bookings — a single `Ride` with 1..* `RideLeg` rows written in order, each leg potentially having a different mode and driver, with the ride's denormalized totals (`leg_count`, `is_trip_chain`, `fare_amount`) kept in sync |
| **Day / Time** | Day 20 (Wed 25 Nov) · ~4 hours |
| **Prerequisites** | [Step 3.03](03-fare-calculator.md) — `FareCalculator`; [Step 3.05](05-ride-lifecycle-and-cancellation.md) — `RideService` with single-leg lifecycle; `Ride` model already has `is_trip_chain`, `leg_count`, `recompute_chain_flags()` |
| **Traces to** | Milestone M3's "booking" criterion · `mock1_home.png` (multi-stop booking) · D-62 (rates as data), D-66 (surge per leg), D-70 (composite key enforcement) |
| **Produces** | `apps/rides/models.py` (add `surge_multiplier`, `is_pakyawan` to `RideLeg` + `get_total_fare()` to `Ride`), `apps/rides/services.py` (extend `RideService` with `request_ride_chain()`, `add_leg()`, `recompute_totals()`), `apps/rides/serializers.py` (add `RideChainRequestSerializer`, `RideLegCreateSerializer`), `apps/rides/views.py` (extend `RideViewSet` with `/chain/` action), `tests/test_ride_chain.py` (13 tests), migration `0006` |

---

## What this step is really doing

The class diagram has a `Ride` that is an **aggregate** of `RideLeg` (weak entity, composite key `ride_id + leg_no`). The "Isang Biyahe" (One Journey) feature lets a passenger book a multi-stop trip in one request:

```
Passenger books:  Home → Market (tricycle) → Office (jeepney)
Creates:          Ride (is_trip_chain=True, leg_count=2)
                  RideLeg #1: origin=Home, dest=Market, mode=TRICYCLE
                  RideLeg #2: origin=Market, dest=Office, mode=JEEPNEY
```

**Key design decisions:**
- The passenger submits **all legs upfront** — no "add stop later" in MVP.
- Each leg computes its own fare via `FareCalculator` (uses the leg's own `mode`, `distance_km`, `surge_multiplier`).
- The `Ride.fare_amount` is the **sum of leg fares** (denormalized for list queries).
- `Ride.is_trip_chain = True` when `leg_count > 1`.
- Each leg can have a **different driver** — matching happens per leg when the previous leg completes (Step 3.08 extends this).
- The first leg's `origin_location` and last leg's `dest_location` are denormalized on `Ride.pickup_location` / `dropoff_location`.

> ⚠️ **Model field names**: Use `origin_location` / `dest_location` / `fare` on `RideLeg` (NOT `pickup`/`dropoff`/`fare_amount`). Use `request_time` / `matched_at` / `ended_at` on `Ride` (NOT `requested_at`/`started_at`/`completed_at`/`cancelled_at`). `RideStatus` enum uses `DRIVER_EN_ROUTE` (NOT `EN_ROUTE`).

---

## The trip chain flow

```
POST /api/rides/chain/  (RideChainRequestSerializer)
    │
    ├─ Validate: all legs have mode_code, origin/dest coords, leg_no sequential
    ├─ Create Ride (REQUESTED, is_trip_chain=True if >1 leg)
    ├─ For each leg in order:
    │   ├─ Create origin/dest Location rows
    │   ├─ Create RideLeg (leg_no, mode, origin_location, dest_location, distance_km, fare)
    │   ├─ FareCalculator.compute() for that leg
    │   └─ Store leg.fare
    ├─ Sum leg fares → Ride.fare_amount
    ├─ Ride.recompute_chain_flags()  (sets is_trip_chain, leg_count)
    └─ Dispatch MatchingEngine for LEG #1 only
        (subsequent legs matched when prior leg completes — Step 3.08)
```

---

## Do this

### 0. Before you start (~5 min)

```powershell
Set-Location "C:\Users\MCC IT Admin\Downloads\MIT\CCS670-Object-Orented Software Development\Project\ride-hailingSystem"
docker compose up -d
Set-Location backend
..\.venv\Scripts\Activate.ps1
pytest -q --no-cov
```

**Expected**: `201 passed`

---

### 1. Add serializers for chain booking (~20 min)

**In VS Code — Edit `backend/apps/rides/serializers.py`:**

Append at the end:

```python
class RideLegCreateSerializer(serializers.Serializer):
    """One leg in a trip chain request."""
    leg_no = serializers.IntegerField(min_value=1)
    mode_code = serializers.CharField(max_length=20)
    origin_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    origin_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    dest_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    dest_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    surge_multiplier = serializers.DecimalField(max_digits=4, decimal_places=2, default=Decimal("1.00"))
    is_pakyawan = serializers.BooleanField(default=False)


class RideChainRequestSerializer(serializers.Serializer):
    """Input for POST /api/rides/chain/ — request a multi-leg ride."""
    legs = RideLegCreateSerializer(many=True)
    payment_method_code = serializers.CharField(max_length=20, default="CASH")

    def validate_legs(self, value):
        if not value:
            raise serializers.ValidationError("At least one leg is required.")
        # Check sequential leg_no starting at 1
        leg_nos = sorted([leg["leg_no"] for leg in value])
        if leg_nos != list(range(1, len(value) + 1)):
            raise serializers.ValidationError("leg_no must be sequential starting from 1 (1, 2, 3...).")
        # Check each leg has a valid mode
        for leg in value:
            if not RideModeLookup.objects.filter(mode_code=leg["mode_code"]).exists():
                raise serializers.ValidationError(f"Invalid mode_code: {leg['mode_code']}")
        return value
```

---

### 2. Extend RideService with chain methods (~60 min)

**In VS Code — Edit `backend/apps/rides/services.py`:**

Add these methods to the `RideService` class (after `complete_ride`):

```python
    # ── Trip chain (Isang Biyahe) ──────────────────────────────────

    def request_ride_chain(
        self,
        passenger: Passenger,
        legs_data: list[dict],
        payment_method_code: str = "CASH",
    ) -> Ride:
        """
        Create a multi-leg ride (trip chain) in one transaction.

        Args:
            legs_data: List of dicts with keys:
                leg_no, mode_code, origin_lat, origin_lng, dest_lat, dest_lng,
                surge_multiplier (optional), is_pakyawan (optional)
        """
        if not legs_data:
            raise ValueError("At least one leg is required.")

        # Sort by leg_no to ensure order
        legs_data = sorted(legs_data, key=lambda x: x["leg_no"])

        # Validate leg_no is sequential from 1
        expected_nos = list(range(1, len(legs_data) + 1))
        actual_nos = [leg["leg_no"] for leg in legs_data]
        if actual_nos != expected_nos:
            raise ValueError(f"leg_no must be sequential: expected {expected_nos}, got {actual_nos}")

        # Load all modes upfront
        mode_codes = [leg["mode_code"] for leg in legs_data]
        modes = {
            m.mode_code: m
            for m in RideModeLookup.objects.filter(mode_code__in=mode_codes)
        }
        if len(modes) != len(mode_codes):
            missing = set(mode_codes) - set(modes.keys())
            raise ValueError(f"Invalid mode_code(s): {missing}")

        # Create the parent Ride first (REQUESTED)
        first_leg = legs_data[0]
        last_leg = legs_data[-1]

        # Create origin/dest for first/last leg (denormalized on Ride)
        pickup_loc = Location.objects.create(
            latitude=Decimal(str(first_leg["origin_lat"])),
            longitude=Decimal(str(first_leg["origin_lng"])),
        )
        dropoff_loc = Location.objects.create(
            latitude=Decimal(str(last_leg["dest_lat"])),
            longitude=Decimal(str(last_leg["dest_lng"])),
        )

        # Compute total fare across all legs
        total_fare = Decimal("0.00")
        leg_objects = []  # (leg_data, mode, origin_loc, dest_loc, fare)

        for leg_data in legs_data:
            mode = modes[leg_data["mode_code"]]
            surge = Decimal(str(leg_data.get("surge_multiplier", "1.00")))
            is_pakyawan = leg_data.get("is_pakyawan", False)

            # Create intermediate locations
            origin_loc = Location.objects.create(
                latitude=Decimal(str(leg_data["origin_lat"])),
                longitude=Decimal(str(leg_data["origin_lng"])),
            )
            dest_loc = Location.objects.create(
                latitude=Decimal(str(leg_data["dest_lat"])),
                longitude=Decimal(str(leg_data["dest_lng"])),
            )

            # Distance: Haversine straight-line * 1.3 factor (same as preview)
            from geopy.distance import geodesic
            straight_km = Decimal(str(geodesic(
                (float(leg_data["origin_lat"]), float(leg_data["origin_lng"])),
                (float(leg_data["dest_lat"]), float(leg_data["dest_lng"]))
            ).km))
            distance_km = (straight_km * Decimal("1.3")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            # Compute fare for this leg
            calc = FareCalculator(mode)
            breakdown = calc.compute(
                distance_km=distance_km,
                is_pakyawan=is_pakyawan,
                surge_multiplier=surge,
            )

            leg_objects.append((leg_data, mode, origin_loc, dest_loc, distance_km, breakdown.leg_fare, surge, is_pakyawan))
            total_fare += breakdown.leg_fare

        # Create Ride
        ride = Ride.objects.create(
            passenger=passenger,
            pickup_location=pickup_loc,
            dropoff_location=dropoff_loc,
            mode=modes[first_leg["mode_code"]],  # denormalized: first leg's mode
            status=RideStatus.REQUESTED,
            fare_amount=total_fare,
            is_trip_chain=len(legs_data) > 1,
            leg_count=len(legs_data),
            payment_method_code=payment_method_code,
        )

        # Create all RideLeg rows
        for leg_data, mode, origin_loc, dest_loc, distance_km, fare, surge, is_pakyawan in leg_objects:
            RideLeg.objects.create(
                ride=ride,
                leg_no=leg_data["leg_no"],
                mode=mode,
                origin_location=origin_loc,
                dest_location=dest_loc,
                distance_km=distance_km,
                fare=fare,
                surge_multiplier=surge,
                is_pakyawan=is_pakyawan,
                status=RideStatus.REQUESTED,
            )

        # Dispatch matching for FIRST leg only
        first_leg_data = leg_objects[0][0]
        match_result = self.matching_engine.find_drivers(
            pickup_lat=Decimal(str(first_leg_data["origin_lat"])),
            pickup_lng=Decimal(str(first_leg_data["origin_lng"])),
            mode=modes[first_leg_data["mode_code"]],
        )
        ride.match_id = match_result.match_id
        ride.save(update_fields=["match_id"])

        return ride

    def add_leg(self, ride: Ride, leg_data: dict) -> RideLeg:
        """
        Add a leg to an existing ride (only allowed while ride is REQUESTED).
        Updates leg_count, is_trip_chain, fare_amount.
        """
        if ride.status != RideStatus.REQUESTED:
            raise ValueError("Can only add legs while ride is REQUESTED.")

        # Next leg_no
        next_leg_no = (ride.legs.aggregate(max_no=models.Max("leg_no"))["max_no"] or 0) + 1
        if leg_data.get("leg_no") != next_leg_no:
            raise ValueError(f"leg_no must be {next_leg_no} (next in sequence).")

        mode = RideModeLookup.objects.get(mode_code=leg_data["mode_code"])

        origin_loc = Location.objects.create(
            latitude=Decimal(str(leg_data["origin_lat"])),
            longitude=Decimal(str(leg_data["origin_lng"])),
        )
        dest_loc = Location.objects.create(
            latitude=Decimal(str(leg_data["dest_lat"])),
            longitude=Decimal(str(leg_data["dest_lng"])),
        )

        from geopy.distance import geodesic
        straight_km = Decimal(str(geodesic(
            (float(leg_data["origin_lat"]), float(leg_data["origin_lng"])),
            (float(leg_data["dest_lat"]), float(leg_data["dest_lng"]))
        ).km))
        distance_km = (straight_km * Decimal("1.3")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        calc = FareCalculator(mode)
        breakdown = calc.compute(
            distance_km=distance_km,
            is_pakyawan=leg_data.get("is_pakyawan", False),
            surge_multiplier=Decimal(str(leg_data.get("surge_multiplier", "1.00"))),
        )

        leg = RideLeg.objects.create(
            ride=ride,
            leg_no=next_leg_no,
            mode=mode,
            origin_location=origin_loc,
            dest_location=dest_loc,
            distance_km=distance_km,
            fare=breakdown.leg_fare,
            surge_multiplier=Decimal(str(leg_data.get("surge_multiplier", "1.00"))),
            is_pakyawan=leg_data.get("is_pakyawan", False),
            status=RideStatus.REQUESTED,
        )

        # Update ride totals
        ride.fare_amount = ride.get_total_fare()
        ride.recompute_chain_flags()
        ride.save(update_fields=["fare_amount", "leg_count", "is_trip_chain"])

        # If this was the only leg and now there are 2+, update dropoff_location
        if ride.leg_count == 2:
            ride.dropoff_location = dest_loc
            ride.save(update_fields=["dropoff_location"])

        return leg

    def recompute_totals(self, ride: Ride) -> Ride:
        """
        Recompute fare_amount, leg_count, is_trip_chain from legs.
        Call after any leg is added/removed/repriced.
        """
        ride.fare_amount = ride.get_total_fare()
        ride.recompute_chain_flags()
        return ride
```

---

### 3. Add chain endpoint to views (~30 min)

**In VS Code — Edit `backend/apps/rides/views.py`:**

Add the import at top:
```python
from apps.rides.serializers import RideChainRequestSerializer
```

Add this action to `RideViewSet` (after `complete` action):

```python
    @extend_schema(
        request=RideChainRequestSerializer,
        responses={201: RideSerializer},
    )
    @action(detail=False, methods=["post"], url_path="chain")
    def chain(self, request):
        """Request a multi-leg ride (Isang Biyahe trip chain)."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        passenger = Passenger.objects.get(user=request.user)

        service = RideService()
        ride = service.request_ride_chain(
            passenger=passenger,
            legs_data=data["legs"],
            payment_method_code=data.get("payment_method_code", "CASH"),
        )

        return Response(RideSerializer(ride).data, status=status.HTTP_201_CREATED)
```

Also update `get_serializer_class` to handle the chain action:

```python
    def get_serializer_class(self):
        if self.action == "create":
            return RideRequestSerializer
        if self.action == "chain":
            return RideChainRequestSerializer
        if self.action == "preview":
            return RidePreviewSerializer
        if self.action == "cancel":
            return CancelRideSerializer
        if self.action == "match_state":
            return MatchStateSerializer
        if self.action == "complete":
            return CompleteRideSerializer
        return RideSerializer
```

---

### 4. Unit tests (~45 min)

**In VS Code:**

1. Right-click `backend/tests/` → New File → `test_ride_chain.py`
2. Paste the test block below
3. Save

Create `backend/tests/test_ride_chain.py` — 13 tests:

```python
"""Ride chain (Isang Biyahe) unit tests — multi-leg booking, totals, matching."""

from decimal import Decimal
from unittest.mock import patch

import pytest

from apps.accounts.models import User, Passenger, Driver, Vehicle
from apps.rides.models import RideModeLookup, RideStatus, Location
from apps.rides.services import RideService, MatchResult, MatchStatus
from apps.rides.services import MatchingEngine


# ── Fixtures ────────────────────────────────────────────────────────

@pytest.fixture
def tricycle_mode(db):
    return RideModeLookup.objects.create(
        mode_code="TRICYCLE",
        mode_name="Tricycle",
        base_fare=Decimal("25.00"),
        per_km_rate=Decimal("12.00"),
        seat_capacity=3,
        is_shared=False,
        booking_fee=Decimal("3.00"),
    )


@pytest.fixture
def jeepney_mode(db):
    return RideModeLookup.objects.create(
        mode_code="JEEPNEY",
        mode_name="Jeepney",
        base_fare=Decimal("13.00"),
        per_km_rate=Decimal("2.00"),
        seat_capacity=20,
        is_shared=True,
        booking_fee=Decimal("3.00"),
    )


@pytest.fixture
def passenger_user(db):
    return User.objects.create_user(
        phone="09170000001", password="test", full_name="Test Passenger",
        user_role="PASSENGER",
    )


@pytest.fixture
def passenger(db, passenger_user):
    return Passenger.objects.create(user=passenger_user)


@pytest.fixture
def driver_user(db):
    return User.objects.create_user(
        phone="09170000002", password="test", full_name="Test Driver",
        user_role="DRIVER",
    )


@pytest.fixture
def driver(db, driver_user, tricycle_mode):
    driver = Driver.objects.create(
        user=driver_user, license_number="N01-00-000001",
        accreditation_status="VERIFIED", is_online=True,
    )
    Vehicle.objects.create(
        driver=driver, mode=tricycle_mode,
        plate_number="ABC 1234", model="Honda TMX", capacity=3,
    )
    return driver


@pytest.fixture
def driver2_user(db):
    return User.objects.create_user(
        phone="09170000003", password="test", full_name="Test Driver 2",
        user_role="DRIVER",
    )


@pytest.fixture
def driver2(db, driver2_user, jeepney_mode):
    driver = Driver.objects.create(
        user=driver2_user, license_number="N01-00-000002",
        accreditation_status="VERIFIED", is_online=True,
    )
    Vehicle.objects.create(
        driver=driver, mode=jeepney_mode,
        plate_number="XYZ 5678", model="Sarao Jeepney", capacity=20,
    )
    return driver


@pytest.fixture
def service():
    return RideService()


# ── Chain booking ──────────────────────────────────────────────────

def test_request_chain_two_legs(service, passenger, tricycle_mode, jeepney_mode):
    """Home → Market (tricycle) → Office (jeepney)."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[
            {
                "leg_no": 1,
                "mode_code": "TRICYCLE",
                "origin_lat": "14.2764", "origin_lng": "121.1245",
                "dest_lat": "14.2790", "dest_lng": "121.1260",
            },
            {
                "leg_no": 2,
                "mode_code": "JEEPNEY",
                "origin_lat": "14.2790", "origin_lng": "121.1260",
                "dest_lat": "14.2386", "dest_lng": "121.0562",
            },
        ],
    )

    assert ride.is_trip_chain is True
    assert ride.leg_count == 2
    assert ride.legs.count() == 2
    assert ride.fare_amount > Decimal("0")

    # Check legs in order
    legs = ride.legs.order_by("leg_no")
    assert legs[0].mode == tricycle_mode
    assert legs[1].mode == jeepney_mode
    assert legs[0].leg_no == 1
    assert legs[1].leg_no == 2


def test_request_chain_single_leg_is_not_trip_chain(service, passenger, tricycle_mode):
    """Single leg → is_trip_chain=False."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[{
            "leg_no": 1,
            "mode_code": "TRICYCLE",
            "origin_lat": "14.2764", "origin_lng": "121.1245",
            "dest_lat": "14.2790", "dest_lng": "121.1260",
        }],
    )

    assert ride.is_trip_chain is False
    assert ride.leg_count == 1


def test_request_chain_fare_is_sum_of_legs(service, passenger, tricycle_mode, jeepney_mode):
    """Ride.fare_amount equals sum of leg.fare."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[
            {"leg_no": 1, "mode_code": "TRICYCLE",
             "origin_lat": "14.2764", "origin_lng": "121.1245",
             "dest_lat": "14.2790", "dest_lng": "121.1260"},
            {"leg_no": 2, "mode_code": "JEEPNEY",
             "origin_lat": "14.2790", "origin_lng": "121.1260",
             "dest_lat": "14.2386", "dest_lng": "121.0562"},
        ],
    )

    total_leg_fare = sum(leg.fare for leg in ride.legs.all())
    assert ride.fare_amount == total_leg_fare


def test_request_chain_first_leg_denormalized_on_ride(service, passenger, tricycle_mode, jeepney_mode):
    """First leg origin = ride.pickup_location, last leg dest = ride.dropoff_location."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[
            {"leg_no": 1, "mode_code": "TRICYCLE",
             "origin_lat": "14.2764", "origin_lng": "121.1245",
             "dest_lat": "14.2790", "dest_lng": "121.1260"},
            {"leg_no": 2, "mode_code": "JEEPNEY",
             "origin_lat": "14.2790", "origin_lng": "121.1260",
             "dest_lat": "14.2386", "dest_lng": "121.0562"},
        ],
    )

    # First leg origin
    assert ride.pickup_location.latitude == Decimal("14.2764")
    assert ride.pickup_location.longitude == Decimal("121.1245")
    # Last leg destination
    assert ride.dropoff_location.latitude == Decimal("14.2386")
    assert ride.dropoff_location.longitude == Decimal("121.0562")


def test_request_chain_leg_order_preserved(service, passenger, tricycle_mode, jeepney_mode):
    """Legs created in leg_no order."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[
            {"leg_no": 1, "mode_code": "TRICYCLE",
             "origin_lat": "14.2764", "origin_lng": "121.1245",
             "dest_lat": "14.2790", "dest_lng": "121.1260"},
            {"leg_no": 2, "mode_code": "JEEPNEY",
             "origin_lat": "14.2790", "origin_lng": "121.1260",
             "dest_lat": "14.2386", "dest_lng": "121.0562"},
            {"leg_no": 3, "mode_code": "TRICYCLE",
             "origin_lat": "14.2386", "origin_lng": "121.0562",
             "dest_lat": "14.2764", "dest_lng": "121.1245"},
        ],
    )

    legs = list(ride.legs.order_by("leg_no"))
    assert [leg.mode.mode_code for leg in legs] == ["TRICYCLE", "JEEPNEY", "TRICYCLE"]


def test_request_chain_pakyawan_on_specific_leg(service, passenger, tricycle_mode, jeepney_mode):
    """is_pakyawan can be set per leg."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[
            {"leg_no": 1, "mode_code": "TRICYCLE",
             "origin_lat": "14.2764", "origin_lng": "121.1245",
             "dest_lat": "14.2790", "dest_lng": "121.1260",
             "is_pakyawan": True},
            {"leg_no": 2, "mode_code": "JEEPNEY",
             "origin_lat": "14.2790", "origin_lng": "121.1260",
             "dest_lat": "14.2386", "dest_lng": "121.0562",
             "is_pakyawan": False},
        ],
    )

    legs = ride.legs.order_by("leg_no")
    assert legs[0].is_pakyawan is True
    assert legs[1].is_pakyawan is False
    assert legs[0].mode.is_shared is False  # tricycle not shared but pakyawan works


def test_request_chain_surge_per_leg(service, passenger, tricycle_mode, jeepney_mode):
    """surge_multiplier can be set per leg."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[
            {"leg_no": 1, "mode_code": "TRICYCLE",
             "origin_lat": "14.2764", "origin_lng": "121.1245",
             "dest_lat": "14.2790", "dest_lng": "121.1260",
             "surge_multiplier": "1.50"},
            {"leg_no": 2, "mode_code": "JEEPNEY",
             "origin_lat": "14.2790", "origin_lng": "121.1260",
             "dest_lat": "14.2386", "dest_lng": "121.0562",
             "surge_multiplier": "1.00"},
        ],
    )

    legs = ride.legs.order_by("leg_no")
    assert legs[0].surge_multiplier == Decimal("1.50")
    assert legs[1].surge_multiplier == Decimal("1.00")


def test_request_chain_invalid_mode_code(service, passenger):
    """Invalid mode_code raises ValueError."""
    with pytest.raises(ValueError, match="Invalid mode_code"):
        service.request_ride_chain(
            passenger=passenger,
            legs_data=[{
                "leg_no": 1, "mode_code": "INVALID",
                "origin_lat": "14.2764", "origin_lng": "121.1245",
                "dest_lat": "14.2790", "dest_lng": "121.1260",
            }],
        )


def test_request_chain_non_sequential_leg_no(service, passenger, tricycle_mode):
    """Non-sequential leg_no raises ValueError."""
    with pytest.raises(ValueError, match="leg_no must be sequential"):
        service.request_ride_chain(
            passenger=passenger,
            legs_data=[
                {"leg_no": 1, "mode_code": "TRICYCLE",
                 "origin_lat": "14.2764", "origin_lng": "121.1245",
                 "dest_lat": "14.2790", "dest_lng": "121.1260"},
                {"leg_no": 3, "mode_code": "TRICYCLE",  # skips 2
                 "origin_lat": "14.2790", "origin_lng": "121.1260",
                 "dest_lat": "14.2386", "dest_lng": "121.0562"},
            ],
        )


def test_request_chain_empty_legs(service, passenger):
    """Empty legs list raises ValueError."""
    with pytest.raises(ValueError, match="At least one leg"):
        service.request_ride_chain(
            passenger=passenger,
            legs_data=[],
        )


# ── Add leg to existing ride ──────────────────────────────────────

def test_add_leg_to_requested_ride(service, passenger, tricycle_mode, jeepney_mode):
    """Can add a leg while ride is REQUESTED."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[{
            "leg_no": 1, "mode_code": "TRICYCLE",
            "origin_lat": "14.2764", "origin_lng": "121.1245",
            "dest_lat": "14.2790", "dest_lng": "121.1260",
        }],
    )
    assert ride.leg_count == 1
    assert ride.is_trip_chain is False

    # Add second leg
    new_leg = service.add_leg(ride, {
        "leg_no": 2, "mode_code": "JEEPNEY",
        "origin_lat": "14.2790", "origin_lng": "121.1260",
        "dest_lat": "14.2386", "dest_lng": "121.0562",
    })

    ride.refresh_from_db()
    assert ride.leg_count == 2
    assert ride.is_trip_chain is True
    assert new_leg.leg_no == 2
    assert new_leg.mode == jeepney_mode


def test_add_leg_rejects_after_matched(service, passenger, driver, tricycle_mode):
    """Cannot add leg once ride is MATCHED."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[{
            "leg_no": 1, "mode_code": "TRICYCLE",
            "origin_lat": "14.2764", "origin_lng": "121.1245",
            "dest_lat": "14.2790", "dest_lng": "121.1260",
        }],
    )
    ride = service.accept_match(ride, driver)

    with pytest.raises(ValueError, match="only add legs while ride is REQUESTED"):
        service.add_leg(ride, {
            "leg_no": 2, "mode_code": "TRICYCLE",
            "origin_lat": "14.2790", "origin_lng": "121.1260",
            "dest_lat": "14.2386", "dest_lng": "121.0562",
        })


def test_recompute_totals_after_leg_repriced(service, passenger, tricycle_mode, jeepney_mode):
    """recompute_totals updates fare_amount after leg fare changes."""
    ride = service.request_ride_chain(
        passenger=passenger,
        legs_data=[
            {"leg_no": 1, "mode_code": "TRICYCLE",
             "origin_lat": "14.2764", "origin_lng": "121.1245",
             "dest_lat": "14.2790", "dest_lng": "121.1260"},
            {"leg_no": 2, "mode_code": "JEEPNEY",
             "origin_lat": "14.2790", "origin_lng": "121.1260",
             "dest_lat": "14.2386", "dest_lng": "121.0562"},
        ],
    )
    original_fare = ride.fare_amount

    # Manually change a leg fare (simulating surge update)
    leg = ride.legs.get(leg_no=1)
    leg.fare = leg.fare + Decimal("10.00")
    leg.save()

    # Recompute
    service.recompute_totals(ride)
    ride.refresh_from_db()

    assert ride.fare_amount == original_fare + Decimal("10.00")
```

---

### 5. Run tests and lint (~10 min)

```powershell
# Run chain tests
pytest tests/test_ride_chain.py -v

# Lint
..\.venv\Scripts\ruff.exe check apps tests

# Full suite
pytest -q --no-cov
```

**Expected:**
- `test_ride_chain.py` → **13 passed**
- `ruff` → clean
- Full suite → **214 passed** (201 + 13)

---

### 6. Quick manual check (~5 min)

```powershell
python manage.py shell
```

```python
from decimal import Decimal
from apps.rides.models import RideModeLookup, Passenger
from apps.accounts.models import User
from apps.rides.services import RideService

user = User.objects.get(phone="09170000001")
passenger = Passenger.objects.get(user=user)
tri = RideModeLookup.objects.get(mode_code="TRICYCLE")
jep = RideModeLookup.objects.get(mode_code="JEEPNEY")

service = RideService()

# Book a chain: Home → Market (tricycle) → Office (jeepney)
ride = service.request_ride_chain(
    passenger=passenger,
    legs_data=[
        {"leg_no": 1, "mode_code": "TRICYCLE",
         "origin_lat": "14.2764", "origin_lng": "121.1245",
         "dest_lat": "14.2790", "dest_lng": "121.1260"},
        {"leg_no": 2, "mode_code": "JEEPNEY",
         "origin_lat": "14.2790", "origin_lng": "121.1260",
         "dest_lat": "14.2386", "dest_lng": "121.0562"},
    ],
)
print(f"Ride: {ride.id}, Chain: {ride.is_trip_chain}, Legs: {ride.leg_count}, Total: ₱{ride.fare_amount}")
for leg in ride.legs.order_by("leg_no"):
    print(f"  Leg {leg.leg_no}: {leg.mode.mode_code} ₱{leg.fare}")
```

**Expected:**
```
Ride: <uuid>, Chain: True, Legs: 2, Total: ₱<sum>
  Leg 1: TRICYCLE ₱<fare1>
  Leg 2: JEEPNEY ₱<fare2>
```

Type `exit()` to leave shell.

---

## Verify

- [ ] `pytest tests/test_ride_chain.py` → **13 passed**
- [ ] `ruff check apps tests` → clean
- [ ] `pytest -q` → **214 passed**
- [ ] Chain booking creates Ride with `is_trip_chain=True`, `leg_count=N`
- [ ] Each leg has own mode, distance, fare, surge, pakyawan flag
- [ ] Ride.fare_amount = sum of leg.fare
- [ ] First leg origin = Ride.pickup_location, last leg dest = Ride.dropoff_location
- [ ] Matching dispatched for first leg only (match_id stored)
- [ ] `add_leg()` works while REQUESTED, rejected after MATCHED
- [ ] `recompute_totals()` updates fare_amount, leg_count, is_trip_chain
- [ ] Validation: sequential leg_no, valid mode_codes, at least one leg

---

## Log it

In `steps/PROGRESS.md`:

```markdown
· Step 3.06 — Isang Biyahe: RideService.request_ride_chain() builds multi-leg Ride with per-leg FareCalculator, denormalized totals (fare_amount = Σ leg.fare, is_trip_chain, leg_count), first-leg matching; add_leg()/recompute_totals() for mutations; 13 tests — 214 passed.
```

Commit:

```powershell
Set-Location ..
git add backend/ steps/
git commit -m "feat(ride): add Isang Biyahe trip chain — multi-leg booking with per-leg fare"
git push
```

---

## If it goes wrong

| Symptom | Cause | Fix |
|---|---|---|
| `ValueError: Invalid mode_code` | Mode not in DB | Ensure `seed_lookups` ran; use exact `mode_code` from `RideModeLookup` |
| `leg_no must be sequential` | Client sent 1, 3 | Client must send 1, 2, 3...; validate before API call |
| `Ride.fare_amount` doesn't match sum of legs | `recompute_totals` not called | Call `service.recompute_totals(ride)` after any leg change |
| `add_leg` fails with `leg_no must be X` | Client sent wrong leg_no | Next leg_no is always `max(existing) + 1` |
| Matching not dispatched for leg 2 | By design | Leg 2+ matching happens in Step 3.08 (on prior leg completion) |
| `surge_multiplier` not applied to leg fare | Forgot to pass to `FareCalculator` | Include `surge_multiplier` in `calc.compute()` call |
| `is_pakyawan` ignored on jeepney | `FareCalculator` already handles | `is_pakyawan` works on any mode; booking_fee waived, fare split |
| `RideLeg.surge_multiplier` vs `SurgePeriod` FK confusion | Two different things | `surge_multiplier` is a Decimal field on leg (Bagyo snapshot); `surge` FK is to `SurgePeriod` (Step 3.10) |

---

## After this step

The trip chain booking is complete. The next steps consume it:

**Step 3.07 — Pakyawan grouping**: Group formation, seat capacity, `FARE_SHARE` splitting that sums exactly per leg.

**Step 3.08 — Tracking WebSockets**: Channels consumer; `TRIP_TRACKING` written live; `simulate_driver` management command moves through multi-leg chains.

**Step 3.10 — Bagyo Mode**: Surge windows; the multiplier applied to a leg and recorded on it (`RideLeg.surge_multiplier` Decimal + `RideLeg.surge` FK).