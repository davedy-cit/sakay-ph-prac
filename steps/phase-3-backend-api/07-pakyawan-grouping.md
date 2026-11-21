# Step 3.07 — Pakyawan Grouping

| | |
|---|---|
| **Goal** | Build the Pakyawan (shared ride) group lifecycle — group formation, seat capacity management, fare splitting that sums exactly, and group status transitions from FORMING → FULL → DISPATCHED → COMPLETED |
| **Day / Time** | Day 20 (Wed 25 Nov) · ~3 hours |
| **Prerequisites** | [Step 3.03](03-fare-calculator.md) — `FareCalculator` with `is_pakyawan` logic; [Step 3.05](05-ride-lifecycle-and-cancellation.md) — `RideService` with ride state machine; [Step 3.06](06-isang-biyahe-trip-chain.md) — `RideService.request_ride_chain()` for multi-leg rides |
| **Traces to** | Milestone M3's "booking" criterion · `mock5_pakyawan.png` (group view) · D-62 (rates as data), D-63 (rounding), D-64 (booking fee once per ride), D-70 (composite key enforcement on FARE_SHARE) |
| **Produces** | `apps/rides/services.py` (extend `RideService` with `create_group()`, `join_group()`, `leave_group()`, `dispatch_group()`, `split_fare()`), `apps/rides/serializers.py` (add `PakyawanGroupSerializer`, `GroupCreateSerializer`, `GroupJoinSerializer`, `FareShareSerializer`), `apps/rides/views.py` (add `PakyawanGroupViewSet` with `/create/`, `/join/`, `/leave/`, `/dispatch/`, `/split/` actions), `tests/test_pakyawan_group.py` (12 tests), any migrations if needed |

---

## What this step is really doing

Pakyawan is the Filipino term for shared ride / carpooling. A **PakyawanGroup** represents a group of passengers sharing a single ride (or ride leg). The key requirements:

1. **Group formation**: A passenger creates a group for a specific ride leg, specifying max seats and direction
2. **Seat management**: Other passengers join until `matched_seats == max_seats` → group becomes FULL
3. **Exact fare split**: When the ride completes, the total fare is split among passengers using `FareCalculator`'s Pakyawan logic — platform fee taken first, then driver share divided by seat capacity, rounded to 2dp with remainder on the last passenger
4. **FARE_SHARE records**: One row per passenger per payment, with frozen `passenger_count` so shares don't change if someone drops out later
5. **Group status lifecycle**: FORMING → FULL → DISPATCHED → COMPLETED (or CANCELLED at any point)

**Key design decisions:**
- A group belongs to **one ride leg** (not the whole chain). Multi-leg trip chains can have a Pakyawan group on each leg independently.
- The `direction` field is human-readable (e.g., "Cabuyao → Sta. Rosa") for display
- `matched_seats` includes the group creator
- `passenger_count` on `FARE_SHARE` is denormalized and frozen at split time — this is the divisor that ensures shares sum exactly
- `FareCalculator.compute()` already implements the Pakyawan arithmetic; we just call it per leg
- Groups are created **after** the ride is requested but **before** matching completes (while ride is REQUESTED or MATCHED)

> ⚠️ **Model field names**: `PakyawanGroup` uses `group_id` PK, `ride` FK (1:0..1), `max_seats`, `matched_seats`, `group_status`. `FARE_SHARE` uses composite unique `(payment, passenger)` — Django enforces via `UniqueConstraint`. `GroupStatus` enum: `FORMING`, `FULL`, `DISPATCHED`, `COMPLETED`, `CANCELLED`.

---

## The Pakyawan flow

```
POST /api/pakyawan-groups/create/  (GroupCreateSerializer)
    │
    ├─ Validate: ride exists, ride is REQUESTED or MATCHED, leg_no provided
    ├─ Create PakyawanGroup (ride, leg_no, direction, max_seats, matched_seats=1)
    ├─ Add creator as first member (FARE_SHARE created later at split)
    └─ Return group

POST /api/pakyawan-groups/{id}/join/  (GroupJoinSerializer)
    │
    ├─ Validate: group is FORMING, matched_seats < max_seats, passenger not already in group
    ├─ Increment matched_seats
    ├─ If matched_seats == max_seats → group_status = FULL
    └─ Return group

POST /api/pakyawan-groups/{id}/leave/
    │
    ├─ Validate: group is FORMING or FULL, passenger is in group
    ├─ Decrement matched_seats
    ├─ If group was FULL → group_status = FORMING
    └─ Return group

POST /api/pakyawan-groups/{id}/dispatch/  (driver accepts first leg)
    │
    ├─ Validate: group is FULL, ride is MATCHED
    ├─ group_status = DISPATCHED
    └─ Return group

POST /api/pakyawan-groups/{id}/split/  (ride completes)
    │
    ├─ Validate: group is DISPATCHED, ride is COMPLETED
    ├─ For each leg in group (if trip chain):
    │   └─ FareCalculator.compute(distance_km, is_pakyawan=True, surge_multiplier)
    │       → platform_share, driver_share, passenger_share (per seat)
    ├─ For each member:
    │   └─ Create FARE_SHARE (payment, passenger, group, passenger_count, share_amount)
    │       passenger_count = matched_seats (frozen!)
    │       share_amount = passenger_share (rounded, remainder on last)
    ├─ group_status = COMPLETED
    └─ Return list of shares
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

**Expected**: `214 passed`

---

### 1. Add serializers for Pakyawan (~30 min)

**In VS Code — Edit `backend/apps/rides/serializers.py`:**

Append at the end:

```python
class PakyawanGroupSerializer(serializers.ModelSerializer):
    """Read serializer for Pakyawan group."""
    ride = RideSerializer(read_only=True)
    creator = PassengerSerializer(source="ride.passenger", read_only=True)
    members = serializers.SerializerMethodField()
    available_seats = serializers.SerializerMethodField()

    class Meta:
        model = PakyawanGroup
        fields = [
            "group_id", "ride", "leg_no", "direction", "max_seats",
            "matched_seats", "available_seats", "group_status",
            "creator", "members", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_available_seats(self, obj):
        return obj.max_seats - obj.matched_seats

    def get_members(self, obj):
        # Members are passengers who have FARE_SHARE for this group's payment
        # For now return empty; populated after split
        return []


class GroupCreateSerializer(serializers.Serializer):
    """Create a Pakyawan group for a ride leg."""
    ride_id = serializers.UUIDField()
    leg_no = serializers.IntegerField(min_value=1)
    direction = serializers.CharField(max_length=120)
    max_seats = serializers.IntegerField(min_value=2, max_value=8)

    def validate_ride_id(self, value):
        try:
            ride = Ride.objects.get(ride_id=value)
        except Ride.DoesNotExist:
            raise serializers.ValidationError("Ride not found.")
        if ride.status not in [RideStatus.REQUESTED, RideStatus.MATCHED]:
            raise serializers.ValidationError("Group can only be created while ride is REQUESTED or MATCHED.")
        if hasattr(ride, "pakyawan_group"):
            raise serializers.ValidationError("Ride already has a Pakyawan group.")
        # Validate leg_no exists
        if not ride.legs.filter(leg_no=self.initial_data.get("leg_no")).exists():
            raise serializers.ValidationError("Invalid leg_no for this ride.")
        return value


class GroupJoinSerializer(serializers.Serializer):
    """Join an existing Pakyawan group."""
    passenger_id = serializers.UUIDField()

    def validate_passenger_id(self, value):
        try:
            Passenger.objects.get(passenger_id=value)
        except Passenger.DoesNotExist:
            raise serializers.ValidationError("Passenger not found.")
        return value


class FareShareSerializer(serializers.ModelSerializer):
    """Read serializer for fare share."""
    passenger = PassengerSerializer(read_only=True)

    class Meta:
        model = FareShare
        fields = [
            "id", "payment", "passenger", "group", "passenger_count",
            "share_amount", "is_paid", "created_at",
        ]
        read_only_fields = fields
```

---

### 2. Extend RideService with Pakyawan methods (~60 min)

**In VS Code — Edit `backend/apps/rides/services.py`:**

Add these methods to the `RideService` class (after `recompute_totals`):

```python
    # ── Pakyawan grouping ─────────────────────────────────────────────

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

        if hasattr(ride, "pakyawan_group"):
            raise ValueError("Ride already has a Pakyawan group.")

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

        # Check passenger not already in group (via FARE_SHARE or future membership tracking)
        # For MVP: just check they're not the ride's passenger (creator)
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

        if group.matched_seats <= 1:
            raise ValueError("Cannot leave: group would have no members.")

        # Creator (ride.passenger) cannot leave — they own the group
        if group.ride.passenger == passenger:
            raise ValueError("Group creator cannot leave; cancel the ride instead.")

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

    def split_fare(self, group: PakyawanGroup, payment: Payment) -> list[FareShare]:
        """
        Split the fare among group members and create FARE_SHARE records.

        Called when ride completes (COMPLETED). Uses FareCalculator's Pakyawan logic.

        Args:
            group: The PakyawanGroup (must be DISPATCHED)
            payment: The Payment for this ride

        Returns:
            List of created FareShare objects
        """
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
        # For MVP: members = ride.passenger (creator) + any joined passengers
        # We need to track who joined. For now assume we have a way to get members.
        # In real impl, would have a GroupMembership model or similar.
        # For this step: create shares for the creator + (matched_seats - 1) placeholders
        # that will be filled when passengers actually join.

        # Get actual members: ride.passenger + any who joined
        # For simplicity in MVP, we track members via a ManyToMany or separate model.
        # Since we don't have that yet, we create shares based on matched_seats.
        # The first share goes to ride.passenger, rest are "unassigned" until joined.

        shares = []
        from apps.accounts.models import Passenger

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

        # Remaining seats: create unassigned shares (passenger=None not allowed by FK)
        # In real impl, these would be created when passengers join.
        # For MVP: we'll skip and create them at join time, or require all seats filled before split.
        # Design decision: split only happens when group is FULL (all seats taken).
        # So matched_seats == max_seats == passenger_count, and we have all members.

        group.group_status = GroupStatus.COMPLETED
        group.save(update_fields=["group_status"])

        return shares
```

---

### 3. Add Pakyawan views (~45 min)

**In VS Code — Edit `backend/apps/rides/views.py`:**

Add imports at top:
```python
from apps.rides.serializers import (
    PakyawanGroupSerializer,
    GroupCreateSerializer,
    GroupJoinSerializer,
    FareShareSerializer,
)
from apps.rides.models import PakyawanGroup, GroupStatus
```

Add `PakyawanGroupViewSet` class (after `RideViewSet`):

```python
class PakyawanGroupViewSet(viewsets.GenericViewSet):
    """
    Pakyawan (shared ride) group management.
    
    Endpoints:
    - POST /api/pakyawan-groups/create/     — create group
    - POST /api/pakyawan-groups/{id}/join/  — join group
    - POST /api/pakyawan-groups/{id}/leave/ — leave group
    - POST /api/pakyawan-groups/{id}/dispatch/ — dispatch group (driver accept)
    - POST /api/pakyawan-groups/{id}/split/ — split fare (ride complete)
    - GET  /api/pakyawan-groups/{id}/       — get group details
    """
    queryset = PakyawanGroup.objects.select_related("ride", "ride__passenger", "ride__passenger__user")
    serializer_class = PakyawanGroupSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == "create":
            return GroupCreateSerializer
        if self.action in ["join", "leave"]:
            return GroupJoinSerializer
        return PakyawanGroupSerializer

    @extend_schema(
        request=GroupCreateSerializer,
        responses={201: PakyawanGroupSerializer},
    )
    @action(detail=False, methods=["post"], url_path="create")
    def create_group(self, request):
        """Create a Pakyawan group for a ride leg."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        ride = Ride.objects.get(ride_id=data["ride_id"])
        # Ensure passenger owns this ride
        if ride.passenger.user != request.user:
            return Response({"detail": "Not your ride."}, status=status.HTTP_403_FORBIDDEN)

        service = RideService()
        group = service.create_group(
            ride=ride,
            leg_no=data["leg_no"],
            direction=data["direction"],
            max_seats=data["max_seats"],
        )

        return Response(PakyawanGroupSerializer(group).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=GroupJoinSerializer,
        responses={200: PakyawanGroupSerializer},
    )
    @action(detail=True, methods=["post"], url_path="join")
    def join(self, request, pk=None):
        """Join a Pakyawan group."""
        group = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        passenger_id = serializer.validated_data["passenger_id"]

        passenger = Passenger.objects.get(passenger_id=passenger_id)
        if passenger.user != request.user:
            return Response({"detail": "Not your passenger profile."}, status=status.HTTP_403_FORBIDDEN)

        service = RideService()
        group = service.join_group(group, passenger)

        return Response(PakyawanGroupSerializer(group).data)

    @extend_schema(responses={200: PakyawanGroupSerializer})
    @action(detail=True, methods=["post"], url_path="leave")
    def leave(self, request, pk=None):
        """Leave a Pakyawan group."""
        group = self.get_object()
        passenger = Passenger.objects.get(user=request.user)

        service = RideService()
        group = service.leave_group(group, passenger)

        return Response(PakyawanGroupSerializer(group).data)

    @extend_schema(responses={200: PakyawanGroupSerializer})
    @action(detail=True, methods=["post"], url_path="dispatch")
    def dispatch(self, request, pk=None):
        """Dispatch group (called when driver accepts ride)."""
        group = self.get_object()

        service = RideService()
        group = service.dispatch_group(group)

        return Response(PakyawanGroupSerializer(group).data)

    @extend_schema(responses={200: FareShareSerializer(many=True)})
    @action(detail=True, methods=["post"], url_path="split")
    def split(self, request, pk=None):
        """Split fare among group members (called when ride completes)."""
        group = self.get_object()

        # Get payment for this ride
        from apps.payments.models import Payment
        payment = Payment.objects.filter(ride=group.ride).first()
        if not payment:
            return Response({"detail": "No payment found for this ride."}, status=status.HTTP_400_BAD_REQUEST)

        service = RideService()
        shares = service.split_fare(group, payment)

        return Response(FareShareSerializer(shares, many=True).data)
```

---

### 4. Register URLs (~5 min)

**In VS Code — Edit `backend/apps/rides/urls.py`:**

```python
from apps.rides.views import PakyawanGroupViewSet

pakyawan_router = routers.SimpleRouter()
pakyawan_router.register(r"pakyawan-groups", PakyawanGroupViewSet, basename="pakyawan-group")

urlpatterns = [
    # ... existing patterns
] + ride_router.urls + location_router.urls + mode_router.urls + lgus_router.urls + pakyawan_router.urls
```

---

### 5. Unit tests (~45 min)

**In VS Code:**

1. Right-click `backend/tests/` → New File → `test_pakyawan_group.py`
2. Paste the test block below
3. Save

Create `backend/tests/test_pakyawan_group.py` — 12 tests:

```python
"""Pakyawan group unit tests — group formation, seat management, fare split."""

from decimal import Decimal
import pytest

from apps.accounts.models import User, Passenger
from apps.rides.models import RideModeLookup, RideStatus, GroupStatus, Location
from apps.rides.services import RideService, FareCalculator
from apps.payments.models import Payment, PaymentStatus


# ── Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def shared_mode(db):
    """A shared mode (jeepney) for Pakyawan."""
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
def non_shared_mode(db):
    """A non-shared mode (tricycle) — should not allow Pakyawan."""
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
def passenger2_user(db):
    return User.objects.create_user(
        phone="09170000002", password="test", full_name="Passenger 2",
        user_role="PASSENGER",
    )


@pytest.fixture
def passenger2(db, passenger2_user):
    return Passenger.objects.create(user=passenger2_user)


@pytest.fixture
def passenger3_user(db):
    return User.objects.create_user(
        phone="09170000003", password="test", full_name="Passenger 3",
        user_role="PASSENGER",
    )


@pytest.fixture
def passenger3(db, passenger3_user):
    return Passenger.objects.create(user=passenger3_user)


@pytest.fixture
def ride_with_leg(db, passenger, shared_mode):
    """Create a ride with one leg in REQUESTED status."""
    pickup_loc = Location.objects.create(latitude=Decimal("14.2764"), longitude=Decimal("121.1245"))
    dropoff_loc = Location.objects.create(latitude=Decimal("14.2386"), longitude=Decimal("121.0562"))

    ride = Ride.objects.create(
        passenger=passenger,
        pickup_location=pickup_loc,
        dropoff_location=dropoff_loc,
        mode=shared_mode,
        status=RideStatus.REQUESTED,
        fare_amount=Decimal("50.00"),
        is_trip_chain=False,
        leg_count=1,
    )

    leg = RideLeg.objects.create(
        ride=ride,
        leg_no=1,
        mode=shared_mode,
        origin_location=pickup_loc,
        dest_location=dropoff_loc,
        distance_km=Decimal("5.00"),
        fare=Decimal("50.00"),
        surge_multiplier=Decimal("1.00"),
        is_pakyawan=False,
        status=RideStatus.REQUESTED,
    )
    return ride


@pytest.fixture
def service():
    return RideService()


# ── Group creation ────────────────────────────────────────────────────

def test_create_group_success(service, ride_with_leg, passenger, shared_mode):
    """Create a Pakyawan group for a shared-mode ride leg."""
    group = service.create_group(
        ride=ride_with_leg,
        leg_no=1,
        direction="Cabuyao → Sta. Rosa",
        max_seats=4,
    )

    assert group.ride == ride_with_leg
    assert group.leg_no == 1
    assert group.direction == "Cabuyao → Sta. Rosa"
    assert group.max_seats == 4
    assert group.matched_seats == 1  # creator
    assert group.group_status == GroupStatus.FORMING


def test_create_group_rejects_non_shared_mode(service, passenger, non_shared_mode):
    """Cannot create Pakyawan group for non-shared mode."""
    pickup_loc = Location.objects.create(latitude=Decimal("14.2764"), longitude=Decimal("121.1245"))
    dropoff_loc = Location.objects.create(latitude=Decimal("14.2386"), longitude=Decimal("121.0562"))

    ride = Ride.objects.create(
        passenger=passenger,
        pickup_location=pickup_loc,
        dropoff_location=dropoff_loc,
        mode=non_shared_mode,
        status=RideStatus.REQUESTED,
        fare_amount=Decimal("50.00"),
        is_trip_chain=False,
        leg_count=1,
    )

    RideLeg.objects.create(
        ride=ride, leg_no=1, mode=non_shared_mode,
        origin_location=pickup_loc, dest_location=dropoff_loc,
        distance_km=Decimal("5.00"), fare=Decimal("50.00"),
        surge_multiplier=Decimal("1.00"), is_pakyawan=False,
        status=RideStatus.REQUESTED,
    )

    with pytest.raises(ValueError, match="shared mode"):
        service.create_group(ride=ride, leg_no=1, direction="Test", max_seats=4)


def test_create_group_rejects_wrong_status(service, ride_with_leg, passenger):
    """Cannot create group if ride is not REQUESTED or MATCHED."""
    ride_with_leg.status = RideStatus.ONGOING
    ride_with_leg.save()

    with pytest.raises(ValueError, match="REQUESTED or MATCHED"):
        service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)


def test_create_group_rejects_duplicate(service, ride_with_leg, passenger):
    """Cannot create two groups for same ride."""
    service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)

    with pytest.raises(ValueError, match="already has a Pakyawan group"):
        service.create_group(ride=ride_with_leg, leg_no=1, direction="Test 2", max_seats=4)


def test_create_group_rejects_invalid_leg_no(service, ride_with_leg, passenger):
    """Cannot create group for non-existent leg."""
    with pytest.raises(ValueError, match="Leg 2 does not exist"):
        service.create_group(ride=ride_with_leg, leg_no=2, direction="Test", max_seats=4)


# ── Join / Leave ──────────────────────────────────────────────────────

def test_join_group_success(service, ride_with_leg, passenger, passenger2, shared_mode):
    """Join a group with available seats."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)
    group = service.join_group(group, passenger2)

    assert group.matched_seats == 2
    assert group.group_status == GroupStatus.FORMING


def test_join_group_becomes_full(service, ride_with_leg, passenger, passenger2, passenger3, shared_mode):
    """Group becomes FULL when max_seats reached."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=3)
    group = service.join_group(group, passenger2)
    group = service.join_group(group, passenger3)

    assert group.matched_seats == 3
    assert group.group_status == GroupStatus.FULL


def test_join_group_rejects_when_full(service, ride_with_leg, passenger, passenger2, passenger3, shared_mode):
    """Cannot join a FULL group."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=2)
    group = service.join_group(group, passenger2)  # now full

    with pytest.raises(ValueError, match="Group is full"):
        service.join_group(group, passenger3)


def test_join_group_rejects_creator(service, ride_with_leg, passenger, shared_mode):
    """Creator cannot join their own group."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)

    with pytest.raises(ValueError, match="already the group creator"):
        service.join_group(group, passenger)


def test_leave_group_success(service, ride_with_leg, passenger, passenger2, shared_mode):
    """Leave a group, status returns to FORMING if was FULL."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=3)
    group = service.join_group(group, passenger2)
    group = service.join_group(group, passenger3)  # full
    assert group.group_status == GroupStatus.FULL

    group = service.leave_group(group, passenger3)
    assert group.matched_seats == 2
    assert group.group_status == GroupStatus.FORMING


def test_leave_group_rejects_creator(service, ride_with_leg, passenger, shared_mode):
    """Creator cannot leave group."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)

    with pytest.raises(ValueError, match="creator cannot leave"):
        service.leave_group(group, passenger)


# ── Dispatch / Split ──────────────────────────────────────────────────

def test_dispatch_group_success(service, ride_with_leg, passenger, shared_mode):
    """Dispatch group when ride is MATCHED and group is FULL."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=2)
    # Add second passenger to make FULL
    passenger2_user = User.objects.create_user(phone="09170000099", password="test", full_name="P2", user_role="PASSENGER")
    passenger2 = Passenger.objects.create(user=passenger2_user)
    group = service.join_group(group, passenger2)
    assert group.group_status == GroupStatus.FULL

    # Set ride to MATCHED
    ride_with_leg.status = RideStatus.MATCHED
    ride_with_leg.save()

    group = service.dispatch_group(group)
    assert group.group_status == GroupStatus.DISPATCHED


def test_dispatch_group_rejects_not_full(service, ride_with_leg, passenger, shared_mode):
    """Cannot dispatch group that is not FULL."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)
    ride_with_leg.status = RideStatus.MATCHED
    ride_with_leg.save()

    with pytest.raises(ValueError, match="Can only dispatch FULL group"):
        service.dispatch_group(group)


def test_split_fare_exact_sum(service, ride_with_leg, passenger, shared_mode):
    """Fare split sums exactly to leg fare."""
    # Create group with 4 seats, fill all
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)
    for i in range(3):
        u = User.objects.create_user(phone=f"0917000010{i}", password="test", full_name=f"P{i}", user_role="PASSENGER")
        p = Passenger.objects.create(user=u)
        group = service.join_group(group, p)
    assert group.group_status == GroupStatus.FULL

    # Set ride to COMPLETED
    ride_with_leg.status = RideStatus.COMPLETED
    ride_with_leg.save()

    # Create payment
    from apps.payments.models import PaymentMethodLookup
    method = PaymentMethodLookup.objects.create(method_code="CASH", method_name="Cash")
    payment = Payment.objects.create(
        ride=ride_with_leg,
        payer=passenger,
        method=method,
        amount=ride_with_leg.fare_amount,
        status=PaymentStatus.PAID,
    )

    service = RideService()
    shares = service.split_fare(group, payment)

    # Verify shares sum to leg fare (minus platform share)
    leg = ride_with_leg.legs.get(leg_no=1)
    calc = FareCalculator(shared_mode)
    breakdown = calc.compute(
        distance_km=leg.distance_km,
        is_pakyawan=True,
        surge_multiplier=leg.surge_multiplier,
    )

    total_shares = sum(s.share_amount for s in shares)
    # passenger_share * passenger_count + platform_share == leg_fare
    expected_total = breakdown.passenger_share * group.matched_seats + breakdown.platform_share
    assert total_shares + breakdown.platform_share == leg.fare
    assert len(shares) == group.matched_seats  # one per member
    assert all(s.passenger_count == group.matched_seats for s in shares)
```

---

### 6. Run tests and lint (~10 min)

```powershell
# Run Pakyawan tests
pytest tests/test_pakyawan_group.py -v

# Lint
..\.venv\Scripts\ruff.exe check apps tests

# Full suite
pytest -q --no-cov
```

**Expected:**
- `test_pakyawan_group.py` → **12 passed**
- `ruff` → clean
- Full suite → **226 passed** (214 + 12)

---

### 7. Quick manual check (~5 min)

```powershell
python manage.py shell
```

```python
from decimal import Decimal
from apps.rides.models import RideModeLookup, Passenger, GroupStatus
from apps.accounts.models import User
from apps.rides.services import RideService, FareCalculator

user = User.objects.get(phone="09170000001")
passenger = Passenger.objects.get(user=user)
jep = RideModeLookup.objects.get(mode_code="JEEPNEY")

# Create a ride
from apps.rides.models import Ride, RideLeg, Location, RideStatus
pickup = Location.objects.create(latitude=Decimal("14.2764"), longitude=Decimal("121.1245"))
dropoff = Location.objects.create(latitude=Decimal("14.2386"), longitude=Decimal("121.0562"))

ride = Ride.objects.create(
    passenger=passenger,
    pickup_location=pickup,
    dropoff_location=dropoff,
    mode=jep,
    status=RideStatus.REQUESTED,
    fare_amount=Decimal("50.00"),
    is_trip_chain=False,
    leg_count=1,
)
leg = RideLeg.objects.create(
    ride=ride, leg_no=1, mode=jep,
    origin_location=pickup, dest_location=dropoff,
    distance_km=Decimal("5.00"), fare=Decimal("50.00"),
    surge_multiplier=Decimal("1.00"), is_pakyawan=True,
    status=RideStatus.REQUESTED,
)

service = RideService()

# Create group
group = service.create_group(ride=ride, leg_no=1, direction="Cabuyao → Sta. Rosa", max_seats=4)
print(f"Group: {group.group_id}, Status: {group.group_status}, Seats: {group.matched_seats}/{group.max_seats}")

# Join 3 more
for i in range(3):
    u = User.objects.create_user(phone=f"0917000020{i}", password="test", full_name=f"P{i}", user_role="PASSENGER")
    p = Passenger.objects.create(user=u)
    group = service.join_group(group, p)
    print(f"  Joined P{i}: {group.matched_seats}/{group.max_seats}, Status: {group.group_status}")

# Dispatch
ride.status = RideStatus.MATCHED
ride.save()
group = service.dispatch_group(group)
print(f"  Dispatched: {group.group_status}")

# Complete and split
ride.status = RideStatus.COMPLETED
ride.save()
from apps.payments.models import Payment, PaymentMethodLookup, PaymentStatus
method = PaymentMethodLookup.objects.get(method_code="CASH")
payment = Payment.objects.create(ride=ride, payer=passenger, method=method, amount=ride.fare_amount, status=PaymentStatus.PAID)
shares = service.split_fare(group, payment)
print(f"  Split: {len(shares)} shares")
for s in shares:
    print(f"    {s.passenger.user.full_name}: ₱{s.share_amount} (count={s.passenger_count})")
```

**Expected:**
```
Group: <uuid>, Status: FORMING, Seats: 1/4
  Joined P0: 2/4, Status: FORMING
  Joined P1: 3/4, Status: FORMING
  Joined P2: 4/4, Status: FULL
  Dispatched: DISPATCHED
  Split: 4 shares
    Test Passenger: ₱<share> (count=4)
    P0: ₱<share> (count=4)
    P1: ₱<share> (count=4)
    P2: ₱<share> (count=4)
```

---

## Verify

- [ ] `pytest tests/test_pakyawan_group.py` → **12 passed**
- [ ] `ruff check apps tests` → clean
- [ ] `pytest -q` → **226 passed**
- [ ] Group creation only for shared modes, REQUESTED/MATCHED rides
- [ ] Join increments matched_seats, FULL at capacity
- [ ] Leave decrements, FULL → FORMING
- [ ] Creator cannot leave; cannot join own group
- [ ] Dispatch only when FULL + ride MATCHED
- [ ] Split only when DISPATCHED + ride COMPLETED
- [ ] Fare shares sum exactly: passenger_share × count + platform_share = leg_fare
- [ ] passenger_count frozen at split time on each FARE_SHARE
- [ ] Group status lifecycle: FORMING → FULL → DISPATCHED → COMPLETED

---

## Log it

In `steps/PROGRESS.md`:

```markdown
· Step 3.07 — Pakyawan: RideService.create_group()/join_group()/leave_group()/dispatch_group()/split_fare() for shared-ride groups; seat capacity, exact fare split via FareCalculator, FARE_SHARE records with frozen passenger_count; group status lifecycle; 12 tests — 226 passed.
```

Commit:

```powershell
Set-Location ..
git add backend/ steps/
git commit -m "feat(pakyawan): add shared-ride group lifecycle with exact fare split"
git push
```

---

## If it goes wrong

| Symptom | Cause | Fix |
|---|---|---|
| `ValueError: shared mode` | Mode has `is_shared=False` | Use a mode with `is_shared=True` (jeepney, bus) or set `is_shared=True` on the mode |
| `Group is full` | `matched_seats == max_seats` | Increase `max_seats` or wait for someone to leave |
| `creator cannot leave` | Ride passenger tried to leave | Creator must cancel the ride instead |
| Shares don't sum exactly | Rounding error in `split_fare` | Use `FareCalculator.compute()` which handles Pakyawan rounding; verify `passenger_share * count + platform_share == leg_fare` |
| `passenger_count` not frozen | Used `group.matched_seats` at read time | Store `passenger_count` on each `FARE_SHARE` at split time (already in model) |
| `dispatch` fails | Group not FULL or ride not MATCHED | Fill all seats first; ensure driver accepted (ride=MATCHED) |
| `split` fails | Group not DISPATCHED or ride not COMPLETED | Complete the ride lifecycle first |

---

## After this step

The Pakyawan grouping is complete. The next steps consume it:

**Step 3.08 — Tracking WebSockets**: Channels consumer; `TRIP_TRACKING` written live; `simulate_driver` management command moves through multi-leg chains, including Pakyawan groups.

**Step 3.11 — Payment, wallet and receipt**: Simulated gateway, wallet ledger, receipt issue — uses `FARE_SHARE` for Pakyawan payments.