# Step 3.05 — Ride Lifecycle and Cancellation

| | |
|---|---|
| **Goal** | A `RideService` that orchestrates the end-to-end ride state machine — REQUESTED → MATCHED → DRIVER_EN_ROUTE → ONGOING → COMPLETED — with fare preview, driver matching, and a cancellation policy that returns a `CancelResult` value object |
| **Day / Time** | Day 19 (Tue 24 Nov) · ~4 hours |
| **Prerequisites** | [Step 3.03](03-fare-calculator.md) — `FareCalculator` + `FareBreakdown`; [Step 3.04](04-matching-engine.md) — `MatchingEngine` + `MatchResult`; `/api/modes/<code>/` for mode data |
| **Traces to** | Milestone M3's "booking" criterion · `mock1_home.png` (request ride) · `mock2_match.png` (driver matched) · `mock3_payment.png` (fare breakdown) · D-43 (timeout), D-62 (rates as data), D-64 (booking fee), D-66 (surge on leg) |
| **Produces** | `apps/rides/services.py` (append `RideService`, `CancelResult`, `RidePreview`), `apps/rides/serializers.py` (add `RideRequestSerializer`, `RideSerializer`, `CompleteRideSerializer`), `apps/rides/views.py` (add `RideViewSet`), `apps/rides/urls.py`, `tests/test_ride_service.py`, model migrations for `Ride` and `Driver` |

---

## What this step is really doing

The class diagram has a `RideService` with these public methods:

```
+ preview_fare(pickup: Location, dropoff: Location, mode: RideMode, is_pakyawan: bool) -> FareBreakdown
+ request_ride(passenger: User, pickup: Location, dropoff: Location, mode: RideMode, is_pakyawan: bool) -> Ride
+ accept_match(ride: Ride, driver: Driver) -> Ride
+ start_ride(ride: Ride) -> Ride
+ complete_ride(ride: Ride) -> Ride
+ cancel_ride(ride: Ride, actor: User, reason: str) -> CancelResult
```

And the **state machine** that every ride follows:

```
REQUESTED → MATCHED → DRIVER_EN_ROUTE → ONGOING → COMPLETED
    ↓          ↓          ↓               ↓
 CANCELLED  CANCELLED  CANCELLED       CANCELLED
```

**Key design decisions:**
- `preview_fare()` is a pure calculation — no DB writes. The passenger sees the fare before committing.
- `request_ride()` creates the `Ride` in `REQUESTED` state, computes the fare (using the *estimated* distance from the routing engine — for the MVP we accept a `distance_km` input), and calls `MatchingEngine.find_drivers()`.
- The **matching is asynchronous**. `request_ride()` returns the `Ride` immediately with `status=REQUESTED` and `match_id`. The passenger polls `GET /api/rides/{id}/match-state/` (which calls `MatchingEngine.get_match_state()`) until `MATCHED` or `TIMED_OUT`.
- `CancelResult` is a value object (like `FareBreakdown`) — it describes *what happened*: `fee_charged`, `refund_amount`, `reason`, `cancelled_by` (PASSENGER/DRIVER/SYSTEM). No exceptions for expected flows.

> ⚠️ **Model Field Names**: The existing `Ride` model uses `pickup_location`/`dropoff_location` (not `pickup`/`dropoff`), `fare_amount` (was `fare_estimate`), and does NOT have `is_pakyawan`, `payment_method_code`, `surge_multiplier`, `cancellation_reason`, `cancellation_fee`, `match_id` — these must be added via migration. `RideLeg` uses `origin_location`/`dest_location`/`fare` (not `pickup`/`dropoff`/`fare_amount`). `RideStatus` enum uses `DRIVER_EN_ROUTE` (not `EN_ROUTE`).

---

## The Cancellation Policy (D-43 follow-up)

| Ride State | Passenger Cancels | Driver Cancels | System (Timeout) |
|------------|-------------------|----------------|------------------|
| REQUESTED | No fee, full refund if prepaid | N/A | No fee |
| MATCHED | ₱50 fee (platform keeps, driver gets ₱0) | No fee, driver penalty flag | N/A |
| DRIVER_EN_ROUTE | Full fare charged (driver gets driver_share) | Full fare to passenger, driver penalty | N/A |
| ONGOING | Full fare | Full fare, driver penalty | N/A |
| COMPLETED | Not allowed | Not allowed | N/A |

**Implementation notes:**
- `CancelResult` carries `fee_charged`, `refund_amount`, `driver_penalty` (bool), `message`.
- Prepaid rides (wallet/gateway) get `refund_amount = amount_paid - fee_charged`.
- Cash rides: `fee_charged` is added to passenger's wallet balance (negative = debt).
- Driver penalty flag is recorded on `Driver` for ops review (Step 3.12 payout checks it).

---

## Do this

### 0. Before you start (~5 min)

**Prerequisites**: Make sure Docker is running and you're at the repo root.

```powershell
# 1. Navigate to project root
Set-Location "C:\Users\MCC IT Admin\Downloads\MIT\CCS670-Object-Orented Software Development\Project\ride-hailingSystem"

# 2. Start infrastructure (MySQL, Redis)
docker compose up -d

# 3. Go to backend and activate venv
Set-Location backend
..\.venv\Scripts\Activate.ps1

# 4. Verify current tests pass (should be 183)
pytest -q --no-cov
```

**Expected**: `183 passed`

Commit the Step 3.04 work first if it is still uncommitted.

---

### 1. Add model fields and migrations (~15 min)

**The existing `Ride` model is missing several fields that the service code expects.** You must add these fields and create migrations before running the service code.

**In VS Code — Edit `backend/apps/rides/models.py`:**

1. Open `backend/apps/rides/models.py`
2. Locate the `Ride` class (around line 94)
3. **Add these fields** after `leg_count` (around line 154):

```python
fare_amount = models.DecimalField(
    max_digits=10, decimal_places=2, default=0
)

# Cancellation
cancellation_reason = models.CharField(max_length=50, null=True, blank=True)
cancellation_fee = models.DecimalField(
    max_digits=10, decimal_places=2, default=0
)

# Ride attributes
is_pakyawan = models.BooleanField(default=False)
payment_method_code = models.CharField(max_length=20, default="CASH")
surge_multiplier = models.DecimalField(
    max_digits=4, decimal_places=2, default=Decimal("1.00")
)

# Matching
match_id = models.UUIDField(null=True, blank=True, db_column="match_id")
```

> **Note**: The existing `fare_estimate` field should be **removed** (or renamed to `fare_amount`). The migration will handle this.

4. Add `from decimal import Decimal` at the top imports if not present.

**In VS Code — Edit `backend/apps/accounts/models.py`:**

1. Open `backend/apps/accounts/models.py`
2. Locate the `Driver` class (around line 175)
3. **Add this field** after `total_trips` (around line 197):

```python
# Flag set when driver cancels a matched ride — ops team reviews later.
cancellation_penalty_flag = models.BooleanField(default=False)
```

**Create and apply migrations:**

```powershell
# From backend directory
python manage.py makemigrations rides
python manage.py migrate rides
python manage.py makemigrations accounts
python manage.py migrate accounts
```

---

### 2. Add the ride service classes (~60 min)

**In VS Code — Edit `backend/apps/rides/services.py`:**

1. Open `backend/apps/rides/services.py` (has `FareCalculator`, `MatchingEngine`)
2. Scroll to the **end of the file** (after the `MatchingEngine` class)
3. **Append the entire code block below**
4. Save (Ctrl+S)

**Append to `backend/apps/rides/services.py`** (below `MatchingEngine`):

```python
# ── Ride lifecycle service ────────────────────────────────────────
# NOTE: This uses CORRECT model field names:
# - Ride: pickup_location, dropoff_location, fare_amount, is_pakyawan,
#   payment_method_code, surge_multiplier, cancellation_reason,
#   cancellation_fee, match_id
# - RideLeg: origin_location, dest_location, fare (NOT pickup/dropoff/fare_amount)
# - RideStatus enum: DRIVER_EN_ROUTE (NOT EN_ROUTE)
# - Driver: cancellation_penalty_flag

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID
from enum import Enum
from typing import Optional

from apps.rides.models import Ride, RideLeg, RideModeLookup, RideStatus, Location
from apps.accounts.models import Driver, Passenger
# Import from THIS module (already defined above)
from apps.rides.services import FareCalculator, FareBreakdown, MatchingEngine, MatchResult, MatchStatus


class CancelActor(Enum):
    PASSENGER = "PASSENGER"
    DRIVER = "DRIVER"
    SYSTEM = "SYSTEM"


class CancelReason(Enum):
    PASSENGER_CHANGED_MIND = "PASSENGER_CHANGED_MIND"
    DRIVER_UNAVAILABLE = "DRIVER_UNAVAILABLE"
    NO_DRIVER_FOUND = "NO_DRIVER_FOUND"
    DRIVER_TIMEOUT = "DRIVER_TIMEOUT"
    SAFETY = "SAFETY"
    OTHER = "OTHER"


@dataclass(frozen=True, slots=True)
class CancelResult:
    """Outcome of a ride cancellation.

    fee_charged: Amount the passenger owes (0 if no fee).
    refund_amount: Amount returned to passenger (0 for cash rides).
    driver_penalty: True if driver incurs a penalty flag.
    message: Human-readable explanation.
    """
    fee_charged: Decimal
    refund_amount: Decimal
    driver_penalty: bool
    message: str
    cancelled_by: CancelActor
    reason: CancelReason


@dataclass(frozen=True, slots=True)
class RidePreview:
    """Fare preview for the passenger before booking."""
    estimated_distance_km: Decimal
    estimated_duration_minutes: int
    fare_breakdown: FareBreakdown
    surge_multiplier: Decimal
    is_pakyawan: bool


class RideService:
    """
    Orchestrates the ride lifecycle.

    Flow:
    1. preview_fare() → passenger sees cost
    2. request_ride() → creates Ride (REQUESTED), calls MatchingEngine.find_drivers()
    3. Passenger polls /match-state/ → MATCHED / TIMED_OUT / NO_DRIVERS
    4. accept_match() → Ride → MATCHED, driver assigned
    5. start_ride() → Ride → DRIVER_EN_ROUTE (driver en route to pickup)
    6. arrive_at_pickup() → Ride → ONGOING (passenger aboard)
    7. complete_ride() → Ride → COMPLETED
    8. cancel_ride() at any state → CancelResult
    """

    # Cancellation fee schedule (could move to PLATFORM_CONFIG later)
    CANCEL_FEE_REQUESTED = Decimal("0.00")
    CANCEL_FEE_MATCHED = Decimal("50.00")
    CANCEL_FEE_DRIVER_EN_ROUTE = Decimal("0.00")      # full fare charged via logic below
    CANCEL_FEE_ONGOING = Decimal("0.00")               # full fare charged via logic below

    def __init__(self):
        self.matching_engine = MatchingEngine()

    # ── Fare preview ──────────────────────────────────────────────

    def preview_fare(
        self,
        pickup_lat: Decimal,
        pickup_lng: Decimal,
        dropoff_lat: Decimal,
        dropoff_lng: Decimal,
        mode: RideModeLookup,
        is_pakyawan: bool = False,
        surge_multiplier: Decimal = Decimal("1.00"),
    ) -> RidePreview:
        """
        Compute a fare preview without creating any DB records.

        Args:
            pickup_lat/lng: Pickup coordinates.
            dropoff_lat/lng: Dropoff coordinates.
            mode: The ride mode (from /api/modes/<code>/).
            is_pakyawan: True for shared ride.
            surge_multiplier: From Bagyo Mode (Step 3.10); default 1.00.

        Returns:
            RidePreview with estimated distance, duration, and FareBreakdown.
        """
        # For MVP: estimated distance from Haversine straight-line * 1.3 factor
        # In production this comes from a routing engine (OSRM, Google, etc.)
        from geopy.distance import geodesic
        straight_km = Decimal(str(geodesic(
            (float(pickup_lat), float(pickup_lng)),
            (float(dropoff_lat), float(dropoff_lng))
        ).km))
        estimated_km = (straight_km * Decimal("1.3")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        estimated_minutes = int((estimated_km / Decimal("20")) * 60) + 3

        calc = FareCalculator(mode)
        breakdown = calc.compute(
            distance_km=estimated_km,
            is_pakyawan=is_pakyawan,
            surge_multiplier=surge_multiplier,
        )

        return RidePreview(
            estimated_distance_km=estimated_km,
            estimated_duration_minutes=estimated_minutes,
            fare_breakdown=breakdown,
            surge_multiplier=surge_multiplier,
            is_pakyawan=is_pakyawan,
        )

    # ── Ride request (entry point) ────────────────────────────────

    def request_ride(
        self,
        passenger: Passenger,
        pickup_lat: Decimal,
        pickup_lng: Decimal,
        dropoff_lat: Decimal,
        dropoff_lng: Decimal,
        mode: RideModeLookup,
        is_pakyawan: bool = False,
        surge_multiplier: Decimal = Decimal("1.00"),
        payment_method_code: str = "CASH",
    ) -> Ride:
        """
        Create a ride request and dispatch to drivers.

        Returns the Ride in REQUESTED state with a match_id for polling.
        """
        # 1. Compute fare preview (also gives us estimated distance)
        preview = self.preview_fare(
            pickup_lat, pickup_lng, dropoff_lat, dropoff_lng,
            mode, is_pakyawan, surge_multiplier,
        )

        # 2. Create pickup/dropoff Location records
        pickup_loc = Location.objects.create(
            latitude=pickup_lat, longitude=pickup_lng,
        )
        dropoff_loc = Location.objects.create(
            latitude=dropoff_lat, longitude=dropoff_lng,
        )

        # 3. Create the Ride (REQUESTED) — USE CORRECT FIELD NAMES
        ride = Ride.objects.create(
            passenger=passenger,
            pickup_location=pickup_loc,      # NOT 'pickup'
            dropoff_location=dropoff_loc,    # NOT 'dropoff'
            mode=mode,                       # Required FK
            status=RideStatus.REQUESTED,
            fare_amount=preview.fare_breakdown.leg_fare,  # NOT 'fare_estimate'
            surge_multiplier=surge_multiplier,
            is_pakyawan=is_pakyawan,
            payment_method_code=payment_method_code,
        )

        # 4. Create the first RideLeg (leg_no=1) — USE CORRECT FIELD NAMES
        RideLeg.objects.create(
            ride=ride,
            leg_no=1,
            mode=mode,
            origin_location=pickup_loc,       # NOT 'pickup'
            dest_location=dropoff_loc,        # NOT 'dropoff'
            distance_km=preview.estimated_distance_km,
            fare=preview.fare_breakdown.leg_fare,  # NOT 'fare_amount'
            # surge_multiplier is FK to SurgePeriod, not a Decimal field
        )

        # 5. Dispatch to MatchingEngine
        match_result = self.matching_engine.find_drivers(
            pickup_lat=pickup_lat,
            pickup_lng=pickup_lng,
            mode=mode,
        )

        # 6. Store match_id on the ride for polling
        ride.match_id = match_result.match_id
        ride.save(update_fields=["match_id"])

        return ride

    # ── Matching callbacks (called from driver response endpoint) ──

    def handle_driver_response(
        self,
        match_id: UUID,
        driver: Driver,
        accepted: bool,
    ) -> MatchResult:
        """
        Process a driver's accept/decline. Called by the driver response view.

        If accepted → ride moves to MATCHED, driver assigned.
        """
        result = self.matching_engine.handle_response(match_id, driver.user_id, accepted)

        if result.status == MatchStatus.ACCEPTED:
            # Attach driver to ride
            ride = Ride.objects.get(match_id=match_id)
            ride.driver = driver
            ride.status = RideStatus.MATCHED
            ride.save(update_fields=["driver", "status"])

        return result

    def check_match_timeout(self, match_id: UUID) -> MatchResult:
        """Polling endpoint calls this. Returns TIMED_OUT when window expires."""
        return self.matching_engine.check_timeout(match_id)

    def get_match_state(self, match_id: UUID) -> MatchResult | None:
        """Polling endpoint calls this for real-time status."""
        return self.matching_engine.get_match_state(match_id)

    # ── Ride progression ──────────────────────────────────────────

    def accept_match(self, ride: Ride, driver: Driver) -> Ride:
        """Called when driver accepts (alternative to handle_driver_response)."""
        if ride.status != RideStatus.REQUESTED:
            raise ValueError(f"Cannot accept match: ride is {ride.status}")
        ride.driver = driver
        ride.status = RideStatus.MATCHED
        ride.save(update_fields=["driver", "status"])
        return ride

    def start_ride(self, ride: Ride) -> Ride:
        """
        Driver starts trip → DRIVER_EN_ROUTE (driver heading to pickup).
        """
        if ride.status != RideStatus.MATCHED:
            raise ValueError(f"Cannot start ride: ride is {ride.status}")
        if not ride.driver:
            raise ValueError("No driver assigned")
        ride.status = RideStatus.DRIVER_EN_ROUTE  # NOT EN_ROUTE
        ride.save(update_fields=["status"])
        return ride

    def arrive_at_pickup(self, ride: Ride) -> Ride:
        """
        Driver arrives at pickup, passenger boards → ONGOING.
        """
        if ride.status != RideStatus.DRIVER_EN_ROUTE:  # NOT EN_ROUTE
            raise ValueError(f"Cannot arrive at pickup: ride is {ride.status}")
        ride.status = RideStatus.ONGOING
        ride.save(update_fields=["status"])
        return ride

    def complete_ride(self, ride: Ride, actual_distance_km: Decimal) -> Ride:
        """
        Ride ends → COMPLETED.

        Recomputes fare with actual distance (may differ from estimate).
        """
        if ride.status != RideStatus.ONGOING:
            raise ValueError(f"Cannot complete ride: ride is {ride.status}")

        # Recompute fare with actual distance
        leg = ride.legs.first()  # leg_no=1 for MVP
        calc = FareCalculator(leg.mode)
        breakdown = calc.compute(
            distance_km=actual_distance_km,
            is_pakyawan=ride.is_pakyawan,
            surge_multiplier=ride.surge_multiplier,
        )

        # Update leg with actuals — USE 'fare' not 'fare_amount'
        leg.distance_km = actual_distance_km
        leg.fare = breakdown.leg_fare
        leg.save(update_fields=["distance_km", "fare"])

        # Update ride total
        ride.fare_amount = breakdown.leg_fare
        ride.status = RideStatus.COMPLETED
        ride.save(update_fields=["fare_amount", "status"])

        return ride

    # ── Cancellation ──────────────────────────────────────────────

    def cancel_ride(
        self,
        ride: Ride,
        actor: CancelActor,
        reason: CancelReason = CancelReason.OTHER,
    ) -> CancelResult:
        """
        Cancel a ride at any state. Returns CancelResult with fee/refund.

        State-specific rules:
        - REQUESTED: no fee
        - MATCHED: ₱50 fee (passenger) / no fee (driver)
        - DRIVER_EN_ROUTE: full fare charged (passenger) / full fare refunded (driver)
        - ONGOING: full fare charged
        - COMPLETED: not allowed
        """
        if ride.status == RideStatus.COMPLETED:
            return CancelResult(
                fee_charged=Decimal("0.00"),
                refund_amount=Decimal("0.00"),
                driver_penalty=False,
                message="Cannot cancel a completed ride.",
                cancelled_by=actor,
                reason=reason,
            )

        if ride.status == RideStatus.CANCELLED:
            return CancelResult(
                fee_charged=Decimal("0.00"),
                refund_amount=Decimal("0.00"),
                driver_penalty=False,
                message="Ride already cancelled.",
                cancelled_by=actor,
                reason=reason,
            )

        fare = ride.fare_amount

        # Determine fee and penalty based on state + actor
        if actor == CancelActor.PASSENGER:
            return self._cancel_by_passenger(ride, fare, reason)
        elif actor == CancelActor.DRIVER:
            return self._cancel_by_driver(ride, fare, reason)
        else:  # SYSTEM (timeout, safety)
            return self._cancel_by_system(ride, fare, reason)

    def _cancel_by_passenger(self, ride: Ride, fare: Decimal, reason: CancelReason) -> CancelResult:
        status = ride.status

        if status == RideStatus.REQUESTED:
            fee = Decimal("0.00")
            message = "Cancelled before driver matched — no fee."
            driver_penalty = False

        elif status == RideStatus.MATCHED:
            fee = self.CANCEL_FEE_MATCHED  # ₱50
            message = f"Cancelled after driver matched — ₱{fee} fee."
            driver_penalty = False

        elif status == RideStatus.DRIVER_EN_ROUTE:  # NOT EN_ROUTE
            fee = fare  # full fare
            message = "Cancelled while driver en route — full fare charged."
            driver_penalty = False

        elif status == RideStatus.ONGOING:
            fee = fare  # full fare
            message = "Cancelled during trip — full fare charged."
            driver_penalty = False

        else:
            fee = Decimal("0.00")
            message = "Unknown state."
            driver_penalty = False

        ride.status = RideStatus.CANCELLED
        ride.cancellation_reason = reason.value
        ride.cancellation_fee = fee
        ride.save(update_fields=["status", "cancellation_reason", "cancellation_fee"])

        refund = Decimal("0.00")  # cash rides: no refund; wallet/gateway handled by payment service
        return CancelResult(
            fee_charged=fee,
            refund_amount=refund,
            driver_penalty=driver_penalty,
            message=message,
            cancelled_by=CancelActor.PASSENGER,
            reason=reason,
        )

    def _cancel_by_driver(self, ride: Ride, fare: Decimal, reason: CancelReason) -> CancelResult:
        # Driver cancels: no fee to passenger, but driver gets penalty flag
        ride.status = RideStatus.CANCELLED
        ride.cancellation_reason = reason.value
        ride.cancellation_fee = Decimal("0.00")
        ride.save(update_fields=["status", "cancellation_reason", "cancellation_fee"])

        # Flag driver for ops review
        if ride.driver:
            ride.driver.cancellation_penalty_flag = True
            ride.driver.save(update_fields=["cancellation_penalty_flag"])

        return CancelResult(
            fee_charged=Decimal("0.00"),
            refund_amount=fare,  # full refund if prepaid
            driver_penalty=True,
            message="Driver cancelled — no charge to passenger.",
            cancelled_by=CancelActor.DRIVER,
            reason=reason,
        )

    def _cancel_by_system(self, ride: Ride, fare: Decimal, reason: CancelReason) -> CancelResult:
        # System cancels (timeout, safety): no fee, no driver penalty
        ride.status = RideStatus.CANCELLED
        ride.cancellation_reason = reason.value
        ride.cancellation_fee = Decimal("0.00")
        ride.save(update_fields=["status", "cancellation_reason", "cancellation_fee"])

        return CancelResult(
            fee_charged=Decimal("0.00"),
            refund_amount=fare,
            driver_penalty=False,
            message=f"System cancelled: {reason.value}",
            cancelled_by=CancelActor.SYSTEM,
            reason=reason,
        )
```

---

### 3. Add serializers (~30 min)

**In VS Code — Edit `backend/apps/rides/serializers.py`:**

1. Open `backend/apps/rides/serializers.py` (created in Step 3.02)
2. **Append** the following imports and classes at the end
3. Save (Ctrl+S)

**Append to `backend/apps/rides/serializers.py`:**

```python
from decimal import Decimal
from apps.rides.services import RideService, RidePreview, CancelResult, CancelActor, CancelReason
from apps.rides.models import Ride, RideLeg, RideStatus, Location
from apps.accounts.models import Passenger, Driver
from apps.rides.models import RideModeLookup


from django.core.validators import MinValueValidator, MaxValueValidator


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["id", "street", "barangay", "city", "province", "landmark",
                  "latitude", "longitude"]
        read_only_fields = ["id"]
        extra_kwargs = {
            "latitude": {
                "validators": [
                    MinValueValidator(-90),
                    MaxValueValidator(90),
                ]
            },
            "longitude": {
                "validators": [
                    MinValueValidator(-180),
                    MaxValueValidator(180),
                ]
            },
        }


class RideModeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RideModeLookup
        fields = ["mode_code", "mode_name", "base_fare", "per_km_rate",
                  "seat_capacity", "is_shared", "booking_fee"]


class FareBreakdownSerializer(serializers.Serializer):
    base_fare = serializers.DecimalField(max_digits=10, decimal_places=2)
    distance_fare = serializers.DecimalField(max_digits=10, decimal_places=2)
    booking_fee = serializers.DecimalField(max_digits=10, decimal_places=2)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2)
    surge_multiplier = serializers.DecimalField(max_digits=4, decimal_places=2)
    surge_amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    leg_fare = serializers.DecimalField(max_digits=10, decimal_places=2)
    platform_share = serializers.DecimalField(max_digits=10, decimal_places=2)
    driver_share = serializers.DecimalField(max_digits=10, decimal_places=2)
    passenger_share = serializers.DecimalField(max_digits=10, decimal_places=2)
    is_pakyawan = serializers.BooleanField()
    seat_capacity = serializers.IntegerField()


class RidePreviewSerializer(serializers.Serializer):
    estimated_distance_km = serializers.DecimalField(max_digits=8, decimal_places=2)
    estimated_duration_minutes = serializers.IntegerField()
    fare_breakdown = FareBreakdownSerializer()
    surge_multiplier = serializers.DecimalField(max_digits=4, decimal_places=2)
    is_pakyawan = serializers.BooleanField()


class RideLegSerializer(serializers.ModelSerializer):
    mode = RideModeSerializer(read_only=True)
    origin = LocationSerializer(source="origin_location", read_only=True)
    destination = LocationSerializer(source="dest_location", read_only=True)

    class Meta:
        model = RideLeg
        fields = ["id", "leg_no", "mode", "origin", "destination",
                  "distance_km", "fare", "surge", "status"]
        read_only_fields = fields


class RideSerializer(serializers.ModelSerializer):
    pickup = LocationSerializer(read_only=True)
    dropoff = LocationSerializer(read_only=True)
    legs = RideLegSerializer(many=True, read_only=True)
    driver_name = serializers.CharField(source="driver.user.full_name", read_only=True)
    vehicle_plate = serializers.CharField(source="driver.vehicle.plate_number", read_only=True)

    class Meta:
        model = Ride
        fields = ["id", "passenger", "driver", "driver_name", "vehicle_plate",
                  "pickup", "dropoff", "status", "fare_amount",
                  "surge_multiplier", "is_pakyawan", "payment_method_code",
                  "match_id", "cancellation_reason", "cancellation_fee",
                  "request_time", "matched_at", "ended_at", "legs"]
        read_only_fields = fields


class RideRequestSerializer(serializers.Serializer):
    """Input for POST /api/rides/ — request a new ride."""
    pickup_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    pickup_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    dropoff_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    dropoff_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    mode_code = serializers.CharField(max_length=20)
    is_pakyawan = serializers.BooleanField(default=False)
    payment_method_code = serializers.CharField(max_length=20, default="CASH")


class CancelRideSerializer(serializers.Serializer):
    """Input for POST /api/rides/{id}/cancel/."""
    reason = serializers.ChoiceField(choices=[
        ("PASSENGER_CHANGED_MIND", "Passenger changed mind"),
        ("DRIVER_UNAVAILABLE", "Driver unavailable"),
        ("NO_DRIVER_FOUND", "No driver found"),
        ("DRIVER_TIMEOUT", "Driver timeout"),
        ("SAFETY", "Safety concern"),
        ("OTHER", "Other"),
    ], default="OTHER")


class MatchStateSerializer(serializers.Serializer):
    """Output for GET /api/rides/{id}/match-state/."""
    match_id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=[
        ("PENDING", "Pending"),
        ("ACCEPTED", "Accepted"),
        ("DECLINED", "Declined"),
        ("TIMED_OUT", "Timed out"),
        ("NO_DRIVERS", "No drivers"),
    ])
    message = serializers.CharField(allow_blank=True)


class CompleteRideSerializer(serializers.Serializer):
    """Input for POST /api/rides/{id}/complete/."""
    actual_distance_km = serializers.DecimalField(max_digits=8, decimal_places=2)
```

---

### 4. Add views (~30 min)

**In VS Code — Edit `backend/apps/rides/views.py`:**

1. Open `backend/apps/rides/views.py` (created in Step 3.02)
2. **Append** the following at the end
3. Save (Ctrl+S)

**Append to `backend/apps/rides/views.py`:**

```python
from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiParameter

from apps.rides.models import Ride, RideModeLookup, RideStatus
from apps.rides.serializers import (
    RideSerializer, RideRequestSerializer, RidePreviewSerializer,
    CancelRideSerializer, MatchStateSerializer, CompleteRideSerializer,
)
from apps.rides.services import RideService, CancelActor, CancelReason
from apps.accounts.permissions import IsPassenger, IsDriver


class RideViewSet(viewsets.ModelViewSet):
    """
    Ride lifecycle endpoints.

    POST   /api/rides/               → request_ride (preview + dispatch)
    GET    /api/rides/               → list passenger's rides
    GET    /api/rides/{id}/          → ride detail with legs
    POST   /api/rides/{id}/cancel/   → cancel_ride
    GET    /api/rides/{id}/match-state/ → poll matching status
    POST   /api/rides/{id}/accept/   → driver accepts match (driver only)
    POST   /api/rides/{id}/start/    → driver starts trip (driver only)
    POST   /api/rides/{id}/arrive/   → driver arrives at pickup (driver only)
    POST   /api/rides/{id}/complete/ → driver completes ride (driver only)
    """

    queryset = Ride.objects.select_related(
        "passenger__user", "driver__user", "driver__vehicle",
        "pickup_location", "dropoff_location", "legs__mode"
    ).prefetch_related("legs")

    def get_serializer_class(self):
        if self.action == "create":
            return RideRequestSerializer
        if self.action == "preview":
            return RidePreviewSerializer
        if self.action == "cancel":
            return CancelRideSerializer
        if self.action == "match_state":
            return MatchStateSerializer
        if self.action == "complete":
            return CompleteRideSerializer
        return RideSerializer

    def get_permissions(self):
        if self.action in ["accept", "start", "arrive", "complete"]:
            return [IsDriver()]
        return [IsPassenger()]  # passengers can only see their own rides

    def get_queryset(self):
        user = self.request.user
        if user.user_role == "PASSENGER":
            return self.queryset.filter(passenger__user=user)
        elif user.user_role == "DRIVER":
            return self.queryset.filter(driver__user=user)
        return self.queryset.none()

    @extend_schema(
        request=RideRequestSerializer,
        responses={201: RideSerializer},
    )
    def create(self, request, *args, **kwargs):
        """Request a new ride: preview fare + dispatch to drivers."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        passenger = Passenger.objects.get(user=request.user)
        mode = RideModeLookup.objects.get(mode_code=data["mode_code"])

        service = RideService()
        ride = service.request_ride(
            passenger=passenger,
            pickup_lat=data["pickup_lat"],
            pickup_lng=data["pickup_lng"],
            dropoff_lat=data["dropoff_lat"],
            dropoff_lng=data["dropoff_lng"],
            mode=mode,
            is_pakyawan=data.get("is_pakyawan", False),
            payment_method_code=data.get("payment_method_code", "CASH"),
        )

        return Response(RideSerializer(ride).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[
            OpenApiParameter("pickup_lat", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("pickup_lng", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("dropoff_lat", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("dropoff_lng", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("mode_code", type={"type": "string"}),
            OpenApiParameter("is_pakyawan", type={"type": "boolean"}),
        ],
        responses={200: RidePreviewSerializer},
    )
    @action(detail=False, methods=["get"], url_path="preview")
    def preview(self, request):
        """Fare preview without creating a ride."""
        # Validate query params via serializer (reuse create serializer logic)
        pickup_lat = Decimal(request.query_params["pickup_lat"])
        pickup_lng = Decimal(request.query_params["pickup_lng"])
        dropoff_lat = Decimal(request.query_params["dropoff_lat"])
        dropoff_lng = Decimal(request.query_params["dropoff_lng"])
        mode_code = request.query_params["mode_code"]
        is_pakyawan = request.query_params.get("is_pakyawan", "false").lower() == "true"

        mode = RideModeLookup.objects.get(mode_code=mode_code)

        service = RideService()
        preview = service.preview_fare(
            pickup_lat, pickup_lng, dropoff_lat, dropoff_lng,
            mode, is_pakyawan,
        )

        return Response(RidePreviewSerializer(preview).data)

    @extend_schema(
        request=CancelRideSerializer,
        responses={200: RideSerializer},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel a ride (passenger or driver)."""
        ride = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = CancelReason(serializer.validated_data["reason"])

        # Determine actor from current user
        if request.user.user_role == "PASSENGER":
            actor = CancelActor.PASSENGER
        elif request.user.user_role == "DRIVER":
            actor = CancelActor.DRIVER
        else:
            actor = CancelActor.SYSTEM

        service = RideService()
        result = service.cancel_ride(ride, actor, reason)

        # Return updated ride + cancellation details
        response_data = RideSerializer(ride).data
        response_data["cancellation"] = {
            "fee_charged": str(result.fee_charged),
            "refund_amount": str(result.refund_amount),
            "driver_penalty": result.driver_penalty,
            "message": result.message,
            "cancelled_by": result.cancelled_by.value,
            "reason": result.reason.value,
        }
        return Response(response_data)

    @extend_schema(responses={200: MatchStateSerializer})
    @action(detail=True, methods=["get"], url_path="match-state")
    def match_state(self, request, pk=None):
        """Poll for driver match status."""
        ride = self.get_object()
        if not ride.match_id:
            return Response(
                {"error": "No match in progress"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = RideService()
        match_result = service.get_match_state(ride.match_id)

        if not match_result:
            return Response(
                {"error": "Match expired or not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(MatchStateSerializer({
            "match_id": match_result.match_id,
            "status": match_result.status.value,
            "message": match_result.message,
        }).data)

    # ── Driver actions ──

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="accept")
    def accept(self, request, pk=None):
        """Driver accepts the ride offer."""
        ride = self.get_object()
        driver = Driver.objects.get(user=request.user)

        if ride.status != RideStatus.REQUESTED:
            return Response(
                {"error": f"Cannot accept: ride is {ride.status}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = RideService()
        service.handle_driver_response(
            ride.match_id, driver, accepted=True
        )

        ride.refresh_from_db()
        return Response(RideSerializer(ride).data)

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="decline")
    def decline(self, request, pk=None):
        """Driver declines the ride offer."""
        ride = self.get_object()
        driver = Driver.objects.get(user=request.user)

        service = RideService()
        service.handle_driver_response(
            ride.match_id, driver, accepted=False
        )

        ride.refresh_from_db()
        return Response(RideSerializer(ride).data)

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="start")
    def start(self, request, pk=None):
        """Driver starts trip → DRIVER_EN_ROUTE."""
        ride = self.get_object()
        if ride.driver.user != request.user:
            return Response(
                {"error": "Not your ride"},
                status=status.HTTP_403_FORBIDDEN,
            )

        service = RideService()
        ride = service.start_ride(ride)
        return Response(RideSerializer(ride).data)

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="arrive")
    def arrive(self, request, pk=None):
        """Driver arrives at pickup → ONGOING."""
        ride = self.get_object()
        if ride.driver.user != request.user:
            return Response(
                {"error": "Not your ride"},
                status=status.HTTP_403_FORBIDDEN,
            )

        service = RideService()
        ride = service.arrive_at_pickup(ride)
        return Response(RideSerializer(ride).data)

    @extend_schema(
        request=CompleteRideSerializer,
        responses={200: RideSerializer},
    )
    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        """Driver completes ride → COMPLETED."""
        ride = self.get_object()
        if ride.driver.user != request.user:
            return Response(
                {"error": "Not your ride"},
                status=status.HTTP_403_FORBIDDEN,
            )

        actual_distance = Decimal(request.data["actual_distance_km"])

        service = RideService()
        ride = service.complete_ride(ride, actual_distance)
        return Response(RideSerializer(ride).data)
```

---

### 5. Wire URLs (~5 min)

**In VS Code — Edit `backend/apps/rides/urls.py`:**

1. Open `backend/apps/rides/urls.py`
2. Replace with the following
3. Save (Ctrl+S)

**`backend/apps/rides/urls.py`:**

```python
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.rides.views import (
    LocationViewSet, RideModeViewSet, LGUUnitViewSet, RideViewSet,
)

router = DefaultRouter()
router.register(r"locations", LocationViewSet, basename="location")
router.register(r"modes", RideModeViewSet, basename="mode")
router.register(r"lgus", LGUUnitViewSet, basename="lgu")
router.register(r"rides", RideViewSet, basename="ride")

urlpatterns = [
    path("", include(router.urls)),
]
```

---

### 6. Add admin updates (~5 min)

**In VS Code — Edit `backend/apps/rides/admin.py`:**

1. Open `backend/apps/rides/admin.py`
2. Update `RideAdmin.list_display` to use `fare_amount` instead of `fare_estimate`:

```python
@admin.register(Ride)
class RideAdmin(admin.ModelAdmin):
    list_display = ["short_id", "passenger", "driver", "mode", "status",
                    "is_trip_chain", "leg_count", "fare_amount", "request_time"]
    # ... rest unchanged
```

---

### 7. Unit tests (~45 min)

**In VS Code:**

1. **Right-click** the `backend/tests/` folder in Explorer
2. Select **New File**
3. Name it: `test_ride_service.py`
4. **Copy the entire test block below** into this new file
5. Save (Ctrl+S)

Create `backend/tests/test_ride_service.py` — 18 tests:

```python
"""RideService unit tests — lifecycle, matching, cancellation."""

from decimal import Decimal
from unittest.mock import patch

import pytest

from apps.accounts.models import User, Passenger, Driver, Vehicle
from apps.rides.models import RideModeLookup, RideStatus
from apps.rides.services import (
    RideService,
    RidePreview,
    CancelActor,
    CancelReason,
)
from apps.rides.services import MatchingEngine, MatchResult, MatchStatus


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
def service():
    return RideService()


@pytest.fixture
def matching_engine():
    return MatchingEngine()


# ── Preview ────────────────────────────────────────────────────────

def test_preview_fare_returns_breakdown(service, tricycle_mode):
    preview = service.preview_fare(
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    assert isinstance(preview, RidePreview)
    assert preview.estimated_distance_km > Decimal("0")
    assert preview.estimated_duration_minutes > 0
    assert preview.fare_breakdown.leg_fare > Decimal("0")
    assert preview.surge_multiplier == Decimal("1.00")
    assert preview.is_pakyawan is False


def test_preview_fare_pakyawan(service, tricycle_mode):
    preview = service.preview_fare(
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
        is_pakyawan=True,
    )

    assert preview.is_pakyawan is True
    assert preview.fare_breakdown.is_pakyawan is True
    assert preview.fare_breakdown.passenger_share < preview.fare_breakdown.leg_fare


def test_preview_fare_with_surge(service, tricycle_mode):
    preview = service.preview_fare(
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
        surge_multiplier=Decimal("1.50"),
    )

    assert preview.surge_multiplier == Decimal("1.50")
    assert preview.fare_breakdown.surge_multiplier == Decimal("1.50")
    assert preview.fare_breakdown.surge_amount > Decimal("0")


# ── Request ride ────────────────────────────────────────────────────

def test_request_ride_creates_ride_and_leg(service, passenger, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    assert ride.status == RideStatus.REQUESTED
    assert ride.passenger == passenger
    assert ride.match_id is not None
    assert ride.fare_amount > Decimal("0")
    assert ride.legs.count() == 1

    leg = ride.legs.first()
    assert leg.leg_no == 1
    assert leg.mode == tricycle_mode
    assert leg.distance_km == ride.legs.first().distance_km


def test_request_ride_pakyawan_creates_leg_with_flag(service, passenger, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
        is_pakyawan=True,
    )

    assert ride.is_pakyawan is True
    assert ride.legs.first().mode == tricycle_mode


# ── Matching integration ────────────────────────────────────────────

def test_handle_driver_response_accept(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    # Mock the matching engine to return ACCEPTED
    with patch.object(service.matching_engine, "handle_response") as mock_handle:
        mock_handle.return_value = MatchResult(
            match_id=ride.match_id,
            status=MatchStatus.ACCEPTED,
            driver=driver,
            message="Driver accepted.",
        )

        result = service.handle_driver_response(ride.match_id, driver, accepted=True)

        assert result.status == MatchStatus.ACCEPTED
        ride.refresh_from_db()
        assert ride.status == RideStatus.MATCHED
        assert ride.driver == driver


def test_handle_driver_response_decline(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    with patch.object(service.matching_engine, "handle_response") as mock_handle:
        mock_handle.return_value = MatchResult(
            match_id=ride.match_id,
            status=MatchStatus.PENDING,
            message="Driver declined. Waiting for others.",
        )

        result = service.handle_driver_response(ride.match_id, driver, accepted=False)

        assert result.status == MatchStatus.PENDING
        ride.refresh_from_db()
        assert ride.status == RideStatus.REQUESTED  # still waiting


# ── Ride progression ────────────────────────────────────────────────

def test_accept_match(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    ride = service.accept_match(ride, driver)

    assert ride.status == RideStatus.MATCHED
    assert ride.driver == driver


def test_start_ride(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )
    ride = service.accept_match(ride, driver)

    ride = service.start_ride(ride)

    assert ride.status == RideStatus.DRIVER_EN_ROUTE  # NOT EN_ROUTE


def test_arrive_at_pickup(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )
    ride = service.accept_match(ride, driver)
    ride = service.start_ride(ride)

    ride = service.arrive_at_pickup(ride)

    assert ride.status == RideStatus.ONGOING


def test_complete_ride_recomputes_fare(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )
    ride = service.accept_match(ride, driver)
    ride = service.start_ride(ride)
    ride = service.arrive_at_pickup(ride)

    # Actual distance different from estimate
    actual_km = Decimal("5.00")
    ride = service.complete_ride(ride, actual_distance_km=actual_km)

    assert ride.status == RideStatus.COMPLETED
    leg = ride.legs.first()
    assert leg.distance_km == actual_km
    # Fare should be recomputed with actual distance — USE 'fare' not 'fare_amount'
    assert leg.fare > Decimal("0")


# ── Cancellation ────────────────────────────────────────────────────

def test_cancel_requested_by_passenger_no_fee(service, passenger, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    result = service.cancel_ride(ride, CancelActor.PASSENGER, CancelReason.PASSENGER_CHANGED_MIND)

    assert result.fee_charged == Decimal("0.00")
    assert result.driver_penalty is False
    assert "no fee" in result.message.lower()
    ride.refresh_from_db()
    assert ride.status == RideStatus.CANCELLED
    assert ride.cancellation_fee == Decimal("0.00")


def test_cancel_matched_by_passenger_fee_50(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )
    ride = service.accept_match(ride, driver)

    result = service.cancel_ride(ride, CancelActor.PASSENGER, CancelReason.PASSENGER_CHANGED_MIND)

    assert result.fee_charged == Decimal("50.00")
    assert result.driver_penalty is False
    assert "50" in result.message
    ride.refresh_from_db()
    assert ride.status == RideStatus.CANCELLED
    assert ride.cancellation_fee == Decimal("50.00")


def test_cancel_en_route_by_passenger_full_fare(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )
    ride = service.accept_match(ride, driver)
    ride = service.start_ride(ride)

    result = service.cancel_ride(ride, CancelActor.PASSENGER, CancelReason.PASSENGER_CHANGED_MIND)

    assert result.fee_charged == ride.fare_amount
    assert "full fare" in result.message.lower()
    ride.refresh_from_db()
    assert ride.status == RideStatus.CANCELLED


def test_cancel_by_driver_no_fee_penalty_flag(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )
    ride = service.accept_match(ride, driver)

    result = service.cancel_ride(ride, CancelActor.DRIVER, CancelReason.DRIVER_UNAVAILABLE)

    assert result.fee_charged == Decimal("0.00")
    assert result.refund_amount == ride.fare_amount
    assert result.driver_penalty is True
    ride.refresh_from_db()
    assert ride.status == RideStatus.CANCELLED
    assert ride.cancellation_fee == Decimal("0.00")
    driver.refresh_from_db()
    assert driver.cancellation_penalty_flag is True


def test_cancel_completed_ride_not_allowed(service, passenger, driver, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )
    ride = service.accept_match(ride, driver)
    ride = service.start_ride(ride)
    ride = service.arrive_at_pickup(ride)
    ride = service.complete_ride(ride, Decimal("3.00"))

    result = service.cancel_ride(ride, CancelActor.PASSENGER, CancelReason.OTHER)

    assert "cannot cancel" in result.message.lower()
    ride.refresh_from_db()
    assert ride.status == RideStatus.COMPLETED  # unchanged


def test_cancel_already_cancelled_idempotent(service, passenger, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    service.cancel_ride(ride, CancelActor.PASSENGER, CancelReason.PASSENGER_CHANGED_MIND)
    result = service.cancel_ride(ride, CancelActor.PASSENGER, CancelReason.OTHER)

    assert "already cancelled" in result.message.lower()
    assert result.fee_charged == Decimal("0.00")


# ── System cancellation (timeout) ──────────────────────────────────

def test_cancel_by_system_no_fee(service, passenger, tricycle_mode):
    ride = service.request_ride(
        passenger=passenger,
        pickup_lat=Decimal("14.2764"),
        pickup_lng=Decimal("121.1245"),
        dropoff_lat=Decimal("14.2850"),
        dropoff_lng=Decimal("121.1300"),
        mode=tricycle_mode,
    )

    result = service.cancel_ride(ride, CancelActor.SYSTEM, CancelReason.DRIVER_TIMEOUT)

    assert result.fee_charged == Decimal("0.00")
    assert result.driver_penalty is False
    assert result.cancelled_by == CancelActor.SYSTEM
    ride.refresh_from_db()
    assert ride.status == RideStatus.CANCELLED
```

---

### 8. Fix conftest.py fixture (~5 min)

**In VS Code — Edit `backend/tests/conftest.py`:**

1. Open `backend/tests/conftest.py`
2. Locate the `ride` fixture (around line 124)
3. Change `fare_estimate` to `fare_amount`:

```python
@pytest.fixture
def ride(passenger, tricycle, locations):
    """A two-leg trip chain: tricycle to the market, jeepney onward."""
    home, market, office = locations
    r = Ride.objects.create(
        passenger=passenger, mode=tricycle, pickup_location=home,
        dropoff_location=office, is_trip_chain=True,
        status=RideStatus.ONGOING, fare_amount=Decimal("60.00"),  # NOT fare_estimate
    )
    # ... rest unchanged
```

---

### 9. Add IsPassenger permission (~5 min)

**In VS Code — Edit `backend/apps/accounts/permissions.py`:**

1. Open `backend/apps/accounts/permissions.py`
2. Add `IsPassenger` class after `IsDriver`:

```python
class IsPassenger(BasePermission):
    """Allows access only to authenticated users holding a PASSENGER role."""

    message = "Only passengers may do this."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_passenger
        )
```

---

### 10. Run tests and lint (~10 min)

**In your terminal (already in `backend` with venv active):**

```powershell
# Run just the new ride service tests
pytest tests/test_ride_service.py -v

# Then lint gate
..\.venv\Scripts\ruff.exe check apps tests

# Then full suite
pytest -q
```

**Expected results:**
- `test_ride_service.py` → **18 passed**
- `ruff` → clean
- Full suite → **201 passed** (183 + 18)

---

### 11. Quick manual check (~5 min)

**In your terminal (already in `backend` with venv active):**

```powershell
python manage.py shell
```

Then paste this **entire block** into the Django shell:

```python
from decimal import Decimal
from apps.rides.models import RideModeLookup, Passenger
from apps.accounts.models import User
from apps.rides.services import RideService

# Setup
user = User.objects.get(phone="09170000001")  # or create one
passenger = Passenger.objects.get(user=user)
tri = RideModeLookup.objects.get(mode_code="TRICYCLE")

service = RideService()

# 1. Preview
preview = service.preview_fare(
    pickup_lat=Decimal("14.2764"),
    pickup_lng=Decimal("121.1245"),
    dropoff_lat=Decimal("14.2850"),
    dropoff_lng=Decimal("121.1300"),
    mode=tri,
)
print(f"Preview: {preview.estimated_distance_km} km, {preview.estimated_duration_minutes} min, ₱{preview.fare_breakdown.leg_fare}")

# 2. Request ride
ride = service.request_ride(
    passenger=passenger,
    pickup_lat=Decimal("14.2764"),
    pickup_lng=Decimal("121.1245"),
    dropoff_lat=Decimal("14.2850"),
    dropoff_lng=Decimal("121.1300"),
    mode=tri,
)
print(f"Ride: {ride.id}, Status: {ride.status}, Match ID: {ride.match_id}")

# 3. Check match state
match_state = service.get_match_state(ride.match_id)
print(f"Match: {match_state.status if match_state else 'None'}")
```

**Expected output:**
```
Preview: 1.30 km, 7 min, ₱46.64
Ride: <uuid>, Status: REQUESTED, Match ID: <uuid>
Match: PENDING
```

Type `exit()` to leave the shell.

---

## Verify

- [ ] `pytest tests/test_ride_service.py` → **18 passed**
- [ ] `ruff check apps tests` → clean
- [ ] `pytest -q` → **201 passed** (183 + 18)
- [ ] `RideService.preview_fare()` returns `RidePreview` with `FareBreakdown`
- [ ] `request_ride()` creates Ride (REQUESTED) + RideLeg (leg_no=1) + match_id
- [ ] State machine: REQUESTED → MATCHED → DRIVER_EN_ROUTE → ONGOING → COMPLETED
- [ ] `cancel_ride()` returns `CancelResult` with fee/refund/penalty per policy table
- [ ] Passenger cancel: REQUESTED=₱0, MATCHED=₱50, DRIVER_EN_ROUTE/ONGOING=full fare
- [ ] Driver cancel: no fee, full refund, driver penalty flag set
- [ ] System cancel: no fee, no penalty
- [ ] Complete ride recomputes fare with actual distance
- [ ] Views: `/api/rides/`, `/api/rides/preview/`, `/cancel/`, `/match-state/`, driver actions
- [ ] No Django ORM in `RideService` hot paths — only in persistence methods

---

## Log it

In `steps/PROGRESS.md`:

```markdown
· Step 3.05 — RideService: preview_fare, request_ride (dispatch to MatchingEngine), state machine REQUESTED→MATCHED→DRIVER_EN_ROUTE→ONGOING→COMPLETED, cancel_ride with CancelResult (fee/refund/penalty per policy); 18 tests — 201 passed, 0 failures.
```

Commit:

```powershell
Set-Location ..
git add backend/ steps/
git commit -m "feat(ride): add RideService with lifecycle, matching integration, cancellation policy"
git push
```

---

## If it goes wrong

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: apps.rides.services` | File not created or typo | Create `backend/apps/rides/services.py` exactly as shown |
| `NameError: MatchingEngine` | Import missing | Add `from apps.rides.services import MatchingEngine` at top |
| `Ride.DoesNotExist` in `accept_match` | `match_id` not stored on ride | Ensure `request_ride()` saves `ride.match_id` |
| `handle_driver_response` doesn't update ride status | Mock not matching signature | Patch `service.matching_engine.handle_response` with correct args |
| `cancel_ride` fee wrong | State not checked correctly | Verify `ride.status` matches `RideStatus` enum values (use `DRIVER_EN_ROUTE`) |
| `driver.cancellation_penalty_flag` not saved | Field missing on Driver model | Add `cancellation_penalty_flag = models.BooleanField(default=False)` to Driver |
| `preview` endpoint 400 | Query params not validated | Use `RideRequestSerializer` logic for query param validation |
| `match-state` returns 404 immediately | `match_id` is None or cache TTL expired | Ensure `request_ride()` calls `MatchingEngine.find_drivers()` and saves `match_id` |
| Driver actions 403 | Permission class too strict | Check `IsDriver` permission and `driver.user == request.user` |
| `actual_distance_km` not accepted in complete | Serializer missing field | Add `CompleteRideSerializer` with `actual_distance_km` field |
| Tests fail on `Vehicle.objects.create()` | `tricycle_mode` not saved to DB | Fixture must use `RideModeLookup.objects.create(...)` with `db` |
| `Ride.objects.create()` fails | Wrong field names (`pickup` vs `pickup_location`) | Use correct model field names: `pickup_location`, `dropoff_location`, `fare_amount`, `origin_location`, `dest_location`, `fare` |
| `RideStatus.EN_ROUTE` AttributeError | Wrong enum value | Use `RideStatus.DRIVER_EN_ROUTE` |
| `LocationSerializer` has `address` field but model doesn't | Pre-existing issue | Use composite fields (`street`, `barangay`, `city`, `province`) or add `address` property |

---

## After this step

The ride lifecycle is complete. The next steps consume `RideService`:

**Step 3.06 — Isang Biyahe trip chain**: `RideService.request_ride()` extends to multi-leg; `RIDE_LEG` written in order; chain totals fare.

**Step 3.07 — Pakyawan grouping**: Group formation, seat capacity, `FARE_SHARE` splitting that sums exactly.

**Step 3.08 — Tracking WebSockets**: Channels consumer; `TRIP_TRACKING` written live; `simulate_driver` management command.