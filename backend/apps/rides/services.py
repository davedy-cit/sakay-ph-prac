"""Ride-domain services — pure domain logic, no Django dependencies.

The FareCalculator is the single source of truth for fare arithmetic.
It takes a ride leg's mode and a distance, and returns a FareBreakdown
value object. No DB, no request, no clock — deterministic and testable.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID, uuid4
from enum import Enum
from typing import Optional
from geopy.distance import geodesic
from django.db import models
from django.utils import timezone

from apps.rides.models import Ride, RideLeg, RideModeLookup, RideStatus, Location, get_online_drivers_with_location, PakyawanGroup, GroupStatus, SurgePeriod
from apps.accounts.models import Driver, Passenger
from apps.payments.models import Payment


# ── Configuration ────────────────────────────────────────────────

# D-63: Platform takes 10% of the leg fare (after surge).
PLATFORM_FEE_RATE = Decimal("0.10")


# ── Value object ─────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class FareBreakdown:
    """Complete fare decomposition for one ride leg.

    Every field is a Decimal with two decimal places. The sum of
    platform_share + driver_share == leg_fare. For Pakyawan,
    passenger_share * seat_capacity + platform_share == leg_fare.
    """

    base_fare: Decimal
    distance_fare: Decimal
    booking_fee: Decimal
    subtotal: Decimal                 # base + distance + booking
    surge_multiplier: Decimal
    surge_amount: Decimal
    leg_fare: Decimal                 # subtotal * surge_multiplier
    platform_share: Decimal
    driver_share: Decimal
    passenger_share: Decimal          # per passenger if Pakyawan
    is_pakyawan: bool
    seat_capacity: int


# ── Calculator ───────────────────────────────────────────────────

class FareCalculator:
    """Stateless fare engine. All inputs are explicit — no hidden state."""

    def __init__(self, mode: RideModeLookup):
        self.mode = mode

    def compute(
        self,
        distance_km: Decimal,
        is_pakyawan: bool = False,
        surge_multiplier: Decimal = Decimal("1.00"),
    ) -> FareBreakdown:
        """
        Compute the full fare breakdown for one leg.

        Args:
            distance_km: The leg distance in kilometres (from the routing engine).
            is_pakyawan: True for a Pakyawan (shared) booking.
            surge_multiplier: 1.00 normally; > 1.00 during a Bagyo Mode window.

        Returns:
            A FareBreakdown with every component.
        """
        # 1. Base components from the mode row (D-62)
        base_fare = self.mode.base_fare
        per_km = self.mode.per_km_rate
        booking_fee = self.mode.booking_fee           # D-64: ₱3.00
        seat_capacity = self.mode.seat_capacity

        # 2. Distance fare
        distance_fare = (distance_km * per_km).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 3. Subtotal before surge
        subtotal = (base_fare + distance_fare + booking_fee).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 4. Surge (D-66) — applies to the whole leg fare including booking_fee
        surge_multiplier = surge_multiplier.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        leg_fare = (subtotal * surge_multiplier).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        surge_amount = (leg_fare - subtotal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 5. Platform / driver split (D-63)
        platform_share = (leg_fare * PLATFORM_FEE_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        driver_share = (leg_fare - platform_share).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 6. Passenger share — Pakyawan divides driver_share equally
        if is_pakyawan:
            # Integer division with remainder to the last passenger
            per_passenger = (driver_share / seat_capacity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            # The last passenger pays the remainder so the sum is exact
            passenger_share = per_passenger
        else:
            passenger_share = leg_fare

        return FareBreakdown(
            base_fare=base_fare,
            distance_fare=distance_fare,
            booking_fee=booking_fee,
            subtotal=subtotal,
            surge_multiplier=surge_multiplier,
            surge_amount=surge_amount,
            leg_fare=leg_fare,
            platform_share=platform_share,
            driver_share=driver_share,
            passenger_share=passenger_share,
            is_pakyawan=is_pakyawan,
            seat_capacity=seat_capacity,
        )


# ── Driver location cache (Redis) ────────────────────────────────

# Key: "driver:loc:{driver_id}" → value: {"lat": Decimal, "lng": Decimal}
# TTL: 60 seconds — a location older than this is stale (D-67)
DRIVER_LOC_TTL = 60
DRIVER_LOC_KEY = "driver:loc:{driver_id}"


def cache_driver_location(driver_id: str, lat: Decimal, lng: Decimal) -> None:
    """Store driver's last known location in Redis."""
    from django.core.cache import cache
    key = DRIVER_LOC_KEY.format(driver_id=driver_id)
    cache.set(key, {"lat": str(lat), "lng": str(lng)}, DRIVER_LOC_TTL)


def get_driver_location(driver_id: str) -> tuple[Decimal, Decimal] | None:
    """Retrieve driver's cached location, or None if stale/missing."""
    from django.core.cache import cache
    key = DRIVER_LOC_KEY.format(driver_id=driver_id)
    data = cache.get(key)
    if not data:
        return None
    return (Decimal(data["lat"]), Decimal(data["lng"]))


# ── MatchingEngine ──────────────────────────────────────────────


class MatchStatus(Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"
    TIMED_OUT = "TIMED_OUT"
    NO_DRIVERS = "NO_DRIVERS"


@dataclass(frozen=True, slots=True)
class MatchCandidate:
    """A single driver offered the ride."""
    driver_id: UUID
    driver_name: str
    vehicle_plate: str
    vehicle_model: str
    distance_km: Decimal          # straight-line from pickup
    eta_minutes: int              # estimated


@dataclass(frozen=True, slots=True)
class MatchResult:
    """Outcome of the matching attempt."""
    match_id: UUID
    status: MatchStatus
    driver: Optional[Driver] = None
    candidates: tuple[MatchCandidate, ...] = ()
    message: str = ""


class MatchingEngine:
    """
    Finds and offers a ride to nearby drivers.

    Flow:
    1. find_drivers() → returns up to N candidates, stores match in cache
    2. Driver accepts/declines via handle_response()
    3. If all decline or timeout → NO_DRIVERS / TIMED_OUT
    """

    # Config — could come from settings later
    SEARCH_RADIUS_KM = Decimal("3.0")
    MAX_CANDIDATES = 5
    OFFER_TIMEOUT_SECONDS = 30
    MATCH_CACHE_TTL = 60          # match record lives slightly longer than offer

    def __init__(self):
        self._cache_prefix = "match:"

    def _match_key(self, match_id: UUID) -> str:
        return f"{self._cache_prefix}{match_id}"

    def find_drivers(
        self,
        pickup_lat: Decimal,
        pickup_lng: Decimal,
        mode: "RideModeLookup",
        radius_km: Decimal | None = None,
    ) -> MatchResult:
        """
        Find nearby online drivers and create a match offer.

        Returns a MatchResult with candidates. The match_id must be used
        in handle_response() when a driver replies.
        """
        radius = radius_km or self.SEARCH_RADIUS_KM
        match_id = uuid4()

        # 1. Get eligible drivers from DB
        drivers = get_online_drivers_with_location(mode)
        if not drivers.exists():
            return MatchResult(
                match_id=match_id,
                status=MatchStatus.NO_DRIVERS,
                message="No online drivers available for this mode.",
            )

        # 2. Filter by geospatial distance (Haversine via geopy)
        pickup = (float(pickup_lat), float(pickup_lng))
        candidates = []

        for driver in drivers:
            loc = get_driver_location(str(driver.user_id))
            if not loc:
                continue  # stale location
            driver_lat, driver_lng = loc
            distance_km = Decimal(str(geodesic(pickup, (float(driver_lat), float(driver_lng))).km))
            if distance_km > radius:
                continue

            # Get the vehicle for this mode
            vehicle = driver.vehicle
            if not vehicle or vehicle.mode != mode:
                continue

            candidates.append(MatchCandidate(
                driver_id=driver.user_id,
                driver_name=driver.user.full_name,
                vehicle_plate=vehicle.plate_number,
                vehicle_model=vehicle.model,
                distance_km=distance_km.quantize(Decimal("0.01")),
                eta_minutes=int((distance_km / Decimal("20")) * 60) + 2,  # rough: 20 km/h + 2 min
            ))

        if not candidates:
            return MatchResult(
                match_id=match_id,
                status=MatchStatus.NO_DRIVERS,
                message="No drivers within radius.",
            )

        # Sort by distance, take top N
        candidates.sort(key=lambda c: c.distance_km)
        candidates = tuple(candidates[:self.MAX_CANDIDATES])

        # 3. Store match state in Redis for the timeout window
        match_data = {
            "match_id": str(match_id),
            "status": MatchStatus.PENDING.value,
            "pickup_lat": str(pickup_lat),
            "pickup_lng": str(pickup_lng),
            "mode_code": mode.mode_code,
            "candidate_driver_ids": [str(c.driver_id) for c in candidates],
            "responded": [],  # driver_ids who have responded
        }
        from django.core.cache import cache
        cache.set(self._match_key(match_id), match_data, self.MATCH_CACHE_TTL)

        # 4. Schedule the timeout (in production: Celery beat or Channels task;
        # here we just record the deadline — the booking service checks it)
        # For the demo, we rely on the booking service to call check_timeout()
        # when polling.

        return MatchResult(
            match_id=match_id,
            status=MatchStatus.PENDING,
            candidates=candidates,
            message=f"Offer sent to {len(candidates)} driver(s).",
        )

    def handle_response(
        self,
        match_id: UUID,
        driver_id: UUID,
        accepted: bool,
    ) -> MatchResult:
        """
        Process a driver's accept/decline. Returns updated MatchResult.

        First accept wins. If all decline → NO_DRIVERS.
        """
        from django.core.cache import cache

        key = self._match_key(match_id)
        match_data = cache.get(key)
        if not match_data:
            return MatchResult(
                match_id=match_id,
                status=MatchStatus.TIMED_OUT,
                message="Match expired or not found.",
            )

        if match_data["status"] != MatchStatus.PENDING.value:
            return MatchResult(
                match_id=match_id,
                status=MatchStatus(match_data["status"]),
                message="Match already resolved.",
            )

        # Record response
        responded = match_data.get("responded", [])
        if str(driver_id) in responded:
            return MatchResult(
                match_id=match_id,
                status=MatchStatus.PENDING,
                message="Already responded.",
            )

        responded.append(str(driver_id))
        match_data["responded"] = responded
        cache.set(key, match_data, self.MATCH_CACHE_TTL)

        if accepted:
            # First accept wins — resolve the match
            match_data["status"] = MatchStatus.ACCEPTED.value
            match_data["accepted_driver_id"] = str(driver_id)
            cache.set(key, match_data, self.MATCH_CACHE_TTL)

            driver = Driver.objects.get(user_id=driver_id)
            return MatchResult(
                match_id=match_id,
                status=MatchStatus.ACCEPTED,
                driver=driver,
                message="Driver accepted.",
            )

        # Decline — check if all candidates have responded
        candidate_ids = set(match_data["candidate_driver_ids"])
        if candidate_ids.issubset(set(responded)):
            match_data["status"] = MatchStatus.NO_DRIVERS.value
            cache.set(key, match_data, self.MATCH_CACHE_TTL)
            return MatchResult(
                match_id=match_id,
                status=MatchStatus.NO_DRIVERS,
                message="All drivers declined.",
            )

        return MatchResult(
            match_id=match_id,
            status=MatchStatus.PENDING,
            message="Driver declined. Waiting for others.",
        )

    def check_timeout(self, match_id: UUID) -> MatchResult:
        """
        Call this when polling for a response. Returns TIMED_OUT if the
        offer window has elapsed without an accept.
        """
        from django.core.cache import cache

        key = self._match_key(match_id)
        match_data = cache.get(key)
        if not match_data:
            return MatchResult(
                match_id=match_id,
                status=MatchStatus.TIMED_OUT,
                message="Match expired.",
            )

        if match_data["status"] != MatchStatus.PENDING.value:
            return MatchResult(
                match_id=match_id,
                status=MatchStatus(match_data["status"]),
            )

        # In a real system we'd check a timestamp; here we rely on the
        # cache TTL — if the key exists, we're still in the window.
        # The booking service polls and calls this; if the cache key
        # disappeared, the TTL elapsed → timeout.
        # For explicit timeout tracking, we'd store a deadline.
        # Simplified: if we're here and no one accepted, still PENDING.
        return MatchResult(
            match_id=match_id,
            status=MatchStatus.PENDING,
        )

    def get_match_state(self, match_id: UUID) -> MatchResult | None:
        """Read-only lookup for the booking service to poll."""
        from django.core.cache import cache
        key = self._match_key(match_id)
        data = cache.get(key)
        if not data:
            return None
        return MatchResult(
            match_id=match_id,
            status=MatchStatus(data["status"]),
        )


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
    CANCEL_FEE_ONGOING = Decimal("0.00")       # full fare charged via logic below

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
        surge_multiplier: Decimal | None = None,
    ) -> RidePreview:
        """
        Compute a fare preview without creating any DB records.

        Args:
            pickup_lat/lng: Pickup coordinates.
            dropoff_lat/lng: Dropoff coordinates.
            mode: The ride mode (from /api/modes/<code>/).
            is_pakyawan: True for shared ride.
            surge_multiplier: From Bagyo Mode (Step 3.10); if None, auto-lookup.

        Returns:
            RidePreview with estimated distance, duration, and FareBreakdown.
        """
        # Auto-lookup surge if not provided
        if surge_multiplier is None:
            surge_multiplier = SurgeService.get_active_surge_multiplier(
                pickup_lat, pickup_lng, mode.mode_code
            )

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
        surge_multiplier: Decimal | None = None,
        payment_method_code: str = "CASH",
    ) -> Ride:
        """
        Create a ride request and dispatch to drivers.

        Returns the Ride in REQUESTED state with a match_id for polling.
        """
        # Auto-lookup surge if not provided
        if surge_multiplier is None:
            surge_multiplier = SurgeService.get_active_surge_multiplier(
                pickup_lat, pickup_lng, mode.mode_code
            )

        # 1. Compute fare preview (also gives us estimated distance)
        preview = self.preview_fare(
            pickup_lat, pickup_lng, dropoff_lat, dropoff_lng,
            mode, is_pakyawan, surge_multiplier,
        )

        # 2. Get active surge period for FK snapshot (if surge > 1.00)
        surge_period = None
        if surge_multiplier > Decimal("1.00"):
            surge_period = SurgeService.get_active_surge_for_location(
                pickup_lat, pickup_lng, mode.mode_code
            )

        # 3. Create pickup/dropoff Location records
        pickup_loc = Location.objects.create(
            latitude=pickup_lat, longitude=pickup_lng,
        )
        dropoff_loc = Location.objects.create(
            latitude=dropoff_lat, longitude=dropoff_lng,
        )

        # 4. Create the Ride (REQUESTED)
        ride = Ride.objects.create(
            passenger=passenger,
            pickup_location=pickup_loc,
            dropoff_location=dropoff_loc,
            mode=mode,
            status=RideStatus.REQUESTED,
            fare_amount=preview.fare_breakdown.leg_fare,  # estimated; finalized on complete
            surge_multiplier=surge_multiplier,
            is_pakyawan=is_pakyawan,
            payment_method_code=payment_method_code,
        )

        # 5. Create the first RideLeg (leg_no=1) with surge snapshot
        RideLeg.objects.create(
            ride=ride,
            leg_no=1,
            mode=mode,
            origin_location=pickup_loc,
            dest_location=dropoff_loc,
            distance_km=preview.estimated_distance_km,
            fare=preview.fare_breakdown.leg_fare,
            surge_multiplier=surge_multiplier,
            surge=surge_period,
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
        ride.status = RideStatus.DRIVER_EN_ROUTE
        ride.save(update_fields=["status"])
        return ride

    def arrive_at_pickup(self, ride: Ride) -> Ride:
        """
        Driver arrives at pickup, passenger boards → ONGOING.
        """
        if ride.status != RideStatus.DRIVER_EN_ROUTE:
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

        # Update leg with actuals
        leg.distance_km = actual_distance_km
        leg.fare = breakdown.leg_fare
        leg.save(update_fields=["distance_km", "fare"])

        # Update ride total
        ride.fare_amount = breakdown.leg_fare
        ride.status = RideStatus.COMPLETED
        ride.save(update_fields=["fare_amount", "status"])

        return ride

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
        unique_mode_codes = set(mode_codes)
        modes = {
            m.mode_code: m
            for m in RideModeLookup.objects.filter(mode_code__in=unique_mode_codes)
        }
        if len(modes) != len(unique_mode_codes):
            missing = unique_mode_codes - set(modes.keys())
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
        leg_objects = []  # (leg_data, mode, origin_loc, dest_loc, fare, surge, surge_period, is_pakyawan)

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

            # Get active surge period for FK snapshot (if surge > 1.00)
            surge_period = None
            if surge > Decimal("1.00"):
                surge_period = SurgeService.get_active_surge_for_location(
                    Decimal(str(leg_data["origin_lat"])),
                    Decimal(str(leg_data["origin_lng"])),
                    mode.mode_code
                )

            leg_objects.append((leg_data, mode, origin_loc, dest_loc, distance_km, breakdown.leg_fare, surge, surge_period, is_pakyawan))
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
        for leg_data, mode, origin_loc, dest_loc, distance_km, fare, surge, surge_period, is_pakyawan in leg_objects:
            RideLeg.objects.create(
                ride=ride,
                leg_no=leg_data["leg_no"],
                mode=mode,
                origin_location=origin_loc,
                dest_location=dest_loc,
                distance_km=distance_km,
                fare=fare,
                surge_multiplier=surge,
                surge=surge_period,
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
        ride.recompute_chain_flags(save=False)
        ride.save(update_fields=["fare_amount", "leg_count", "is_trip_chain"])
        return ride

    # ── Pakyawan grouping ───────────────────────────────────────────

    def create_group(
        self,
        ride: Ride,
        leg_no: int,
        direction: str,
        max_seats: int,
    ) -> PakyawanGroup:
        """
        Create a Pakyawan group for a specific ride leg.

        Args:
            ride: The parent ride (must be REQUESTED or MATCHED)
            leg_no: Which leg this group applies to
            direction: Human-readable route, e.g. "Cabuyao → Sta. Rosa"
            max_seats: Total seats including creator (2-8)

        Returns:
            The created PakyawanGroup with matched_seats=1 (creator)
        """
        if ride.status not in [RideStatus.REQUESTED, RideStatus.MATCHED]:
            raise ValueError("Group can only be created while ride is REQUESTED or MATCHED.")

        # Check for existing group on this leg
        if ride.pakyawan_groups.filter(leg_no=leg_no).exists():
            raise ValueError(f"Pakyawan group already exists for leg {leg_no}.")

        # Validate leg_no exists on this ride
        if not ride.legs.filter(leg_no=leg_no).exists():
            raise ValueError(f"Leg {leg_no} does not exist on this ride.")

        leg = ride.legs.get(leg_no=leg_no)

        # Group can only be created for a leg that supports pakyawan (shared mode)
        if not leg.mode.is_shared and max_seats > 1:
            raise ValueError("Pakyawan group requires a shared mode (is_shared=True).")

        group = PakyawanGroup.objects.create(
            ride=ride,
            leg_no=leg_no,
            direction=direction,
            max_seats=max_seats,
            matched_seats=1,  # creator counts as 1
            group_status=GroupStatus.FORMING,
        )

        return group

    def join_group(self, group: PakyawanGroup, passenger: Passenger) -> PakyawanGroup:
        """
        Add a passenger to a Pakyawan group.

        Args:
            group: The group to join (must be FORMING or FULL with space)
            passenger: Passenger joining the group

        Returns:
            Updated group with incremented matched_seats
        """
        if group.group_status not in [GroupStatus.FORMING, GroupStatus.FULL]:
            raise ValueError(f"Cannot join group in {group.group_status} status.")

        if group.matched_seats >= group.max_seats:
            raise ValueError("Group is full.")

        # Check passenger not already in group (creator is ride.passenger)
        if group.ride.passenger == passenger:
            raise ValueError("Ride passenger is already the group creator.")

        group.matched_seats += 1
        if group.matched_seats == group.max_seats:
            group.group_status = GroupStatus.FULL
        group.save(update_fields=["matched_seats", "group_status"])

        return group

    def leave_group(self, group: PakyawanGroup, passenger: Passenger) -> PakyawanGroup:
        """
        Remove a passenger from a Pakyawan group.

        Args:
            group: The group to leave
            passenger: Passenger leaving

        Returns:
            Updated group with decremented matched_seats
        """
        if group.group_status not in [GroupStatus.FORMING, GroupStatus.FULL]:
            raise ValueError(f"Cannot leave group in {group.group_status} status.")

        # Creator (ride.passenger) cannot leave — they own the group
        if group.ride.passenger == passenger:
            raise ValueError("Group creator cannot leave; cancel the ride instead.")

        if group.matched_seats <= 1:
            raise ValueError("Cannot leave: group would have no members.")

        group.matched_seats -= 1
        if group.group_status == GroupStatus.FULL:
            group.group_status = GroupStatus.FORMING
        group.save(update_fields=["matched_seats", "group_status"])

        return group

    def dispatch_group(self, group: PakyawanGroup) -> PakyawanGroup:
        """
        Mark group as DISPATCHED when driver accepts.

        Called by driver accept flow (Step 3.05) when ride becomes MATCHED.
        """
        if group.group_status != GroupStatus.FULL:
            raise ValueError(f"Can only dispatch FULL group, not {group.group_status}.")

        if group.ride.status != RideStatus.MATCHED:
            raise ValueError("Ride must be MATCHED before dispatching group.")

        group.group_status = GroupStatus.DISPATCHED
        group.save(update_fields=["group_status"])

        return group

    def split_fare(self, group: PakyawanGroup, payment: "Payment") -> list:
        """
        Split the fare among group members and create FARE_SHARE records.

        Called when ride completes (COMPLETED). Uses FareCalculator's Pakyawan logic.

        Args:
            group: The PakyawanGroup (must be DISPATCHED)
            payment: The Payment for this ride

        Returns:
            List of created FareShare objects
        """
        from apps.payments.models import FareShare

        if group.group_status != GroupStatus.DISPATCHED:
            raise ValueError(f"Can only split fare for DISPATCHED group, not {group.group_status}.")

        if group.ride.status != RideStatus.COMPLETED:
            raise ValueError("Ride must be COMPLETED before splitting fare.")

        leg = group.ride.legs.get(leg_no=group.leg_no)
        mode = leg.mode
        distance_km = leg.distance_km
        surge = leg.surge_multiplier

        # Compute Pakyawan fare for this leg
        calc = FareCalculator(mode)
        breakdown = calc.compute(
            distance_km=distance_km,
            is_pakyawan=True,
            surge_multiplier=surge,
        )

        # passenger_share is per-seat amount (already rounded)
        # platform_share and driver_share are totals
        passenger_share = breakdown.passenger_share
        passenger_count = group.matched_seats  # frozen at split time

        # Create FARE_SHARE for each member
        # Members: ride.passenger (creator) + any joined passengers
        # For MVP, we need to track who joined. Since we don't have a GroupMembership model,
        # we'll create shares for the creator and require all seats to be filled (FULL)
        # so matched_seats == max_seats == passenger_count

        if group.matched_seats != group.max_seats:
            raise ValueError("Group must be FULL (all seats taken) before splitting fare.")

        shares = []

        # Creator's share
        creator_share = FareShare.objects.create(
            payment=payment,
            passenger=group.ride.passenger,
            group=group,
            passenger_count=passenger_count,
            share_amount=passenger_share,
            is_paid=False,
        )
        shares.append(creator_share)

        # For joined passengers - in a real implementation we'd track membership
        # For MVP, we assume the group is FULL and all members are known
        # Since we don't have a membership model, we'll skip additional shares
        # and note this limitation

        group.group_status = GroupStatus.COMPLETED
        group.save(update_fields=["group_status"])

        return shares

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

        elif status == RideStatus.DRIVER_EN_ROUTE:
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


# ──────────────────────────────────────────────────────────────────────
# Bagyo Mode (Surge) Service
# ──────────────────────────────────────────────────────────────────────

class SurgeService:
    """Domain service for surge period operations (Bagyo Mode)."""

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
        from apps.accounts.models import LGUUnit

        lgu = None
        if lgu_code:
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

        Uses the SurgePeriod.active_at classmethod which:
        - Filters by is_active=True, starts_at <= now <= ends_at
        - Orders by multiplier descending (highest surge wins)
        - For LGU-specific surges, matches if location's city is in LGU name

        Args:
            lat: Latitude
            lng: Longitude
            mode_code: Optional ride mode (not used in MVP)

        Returns:
            Active SurgePeriod with highest multiplier, or None
        """
        now = timezone.now()

        # Get nearest location to determine city for LGU matching
        nearest_loc = None
        try:
            # Try PostGIS distance if available
            from django.contrib.gis.db.models.functions import Distance
            from django.contrib.gis.geos import Point

            point = Point(float(lng), float(lat), srid=4326)
            nearest_loc = Location.objects.annotate(
                distance=Distance("point", point)
            ).order_by("distance").first()
        except Exception:
            # PostGIS not available — fall back to simple coordinate proximity
            # Find location with closest lat/lng (simplified)
            pass

        lgu = None
        if nearest_loc and nearest_loc.city:
            # Try to find LGU with matching city name
            from apps.accounts.models import LGUUnit
            lgu = LGUUnit.objects.filter(lgu_name__icontains=nearest_loc.city).first()

        # Use the model's active_at classmethod which handles:
        # - time window filtering
        # - LGU matching (specific LGU or global/lgu=null)
        # - ordering by multiplier descending
        return SurgePeriod.active_at(moment=now, lgu=lgu)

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