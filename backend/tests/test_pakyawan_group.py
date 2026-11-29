"""Pakyawan group unit tests — group formation, seat management, fare split."""

from decimal import Decimal
import pytest

from apps.accounts.models import User, Passenger
from apps.rides.models import RideModeLookup, RideStatus, GroupStatus, Location, Ride, RideLeg
from apps.rides.services import RideService, FareCalculator
from apps.payments.models import Payment, PaymentMethodLookup, PaymentStatus

# Fixtures are now provided by conftest.py:
# - tricycle_mode, jeepney_mode (shared_mode), uvexpress_mode
# - passenger, passenger_user, driver, driver_user
# - location_cabuyao, location_binan, locations
# - ride, ride_leg
# - service (RideService), engine (MatchingEngine)

def test_create_group_success(service, ride_with_leg, passenger, jeepney_mode):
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


def test_create_group_rejects_non_shared_mode(service, passenger, tricycle_mode):
    """Cannot create Pakyawan group for non-shared mode."""
    pickup_loc = Location.objects.create(latitude=Decimal("14.2764"), longitude=Decimal("121.1245"))
    dropoff_loc = Location.objects.create(latitude=Decimal("14.2386"), longitude=Decimal("121.0562"))

    ride = Ride.objects.create(
        passenger=passenger,
        pickup_location=pickup_loc,
        dropoff_location=dropoff_loc,
        mode=tricycle_mode,
        status=RideStatus.REQUESTED,
        fare_amount=Decimal("50.00"),
        is_trip_chain=False,
        leg_count=1,
    )

    RideLeg.objects.create(
        ride=ride, leg_no=1, mode=tricycle_mode,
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
    """Cannot create two groups for same ride leg."""
    service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)

    with pytest.raises(ValueError, match="already exists for leg 1"):
        service.create_group(ride=ride_with_leg, leg_no=1, direction="Test 2", max_seats=4)


def test_create_group_rejects_invalid_leg_no(service, ride_with_leg, passenger):
    """Cannot create group for non-existent leg."""
    with pytest.raises(ValueError, match="Leg 2 does not exist"):
        service.create_group(ride=ride_with_leg, leg_no=2, direction="Test", max_seats=4)


# ── Join / Leave ──────────────────────────────────────────────────────

def test_join_group_success(service, ride_with_leg, passenger, passenger2, jeepney_mode):
    """Join a group with available seats."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)
    group = service.join_group(group, passenger2)

    assert group.matched_seats == 2
    assert group.group_status == GroupStatus.FORMING


def test_join_group_becomes_full(service, ride_with_leg, passenger, passenger2, passenger3, jeepney_mode):
    """Group becomes FULL when max_seats reached."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=3)
    group = service.join_group(group, passenger2)
    group = service.join_group(group, passenger3)

    assert group.matched_seats == 3
    assert group.group_status == GroupStatus.FULL


def test_join_group_rejects_when_full(service, ride_with_leg, passenger, passenger2, passenger3, jeepney_mode):
    """Cannot join a FULL group."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=2)
    group = service.join_group(group, passenger2)  # now full

    with pytest.raises(ValueError, match="Group is full"):
        service.join_group(group, passenger3)


def test_join_group_rejects_creator(service, ride_with_leg, passenger, jeepney_mode):
    """Creator cannot join their own group."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)

    with pytest.raises(ValueError, match="already the group creator"):
        service.join_group(group, passenger)


def test_leave_group_success(service, ride_with_leg, passenger, passenger2, passenger3, jeepney_mode):
    """Leave a group, status returns to FORMING if was FULL."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=3)
    group = service.join_group(group, passenger2)
    group = service.join_group(group, passenger3)  # full
    assert group.group_status == GroupStatus.FULL

    group = service.leave_group(group, passenger3)
    assert group.matched_seats == 2
    assert group.group_status == GroupStatus.FORMING


def test_leave_group_rejects_creator(service, ride_with_leg, passenger, jeepney_mode):
    """Creator cannot leave group."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)

    with pytest.raises(ValueError, match="creator cannot leave"):
        service.leave_group(group, passenger)


# ── Dispatch / Split ──────────────────────────────────────────────────

def test_dispatch_group_success(service, ride_with_leg, passenger, jeepney_mode):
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


def test_dispatch_group_rejects_not_full(service, ride_with_leg, passenger, jeepney_mode):
    """Cannot dispatch group that is not FULL."""
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)
    ride_with_leg.status = RideStatus.MATCHED
    ride_with_leg.save()

    with pytest.raises(ValueError, match="Can only dispatch FULL group"):
        service.dispatch_group(group)


def test_split_fare_exact_sum(service, ride_with_leg, passenger, jeepney_mode, payment_method):
    """Fare split creates correct share for creator."""
    # Create group with 4 seats, fill all
    group = service.create_group(ride=ride_with_leg, leg_no=1, direction="Test", max_seats=4)
    for i in range(3):
        u = User.objects.create_user(phone=f"0917000010{i}", password="test", full_name=f"P{i}", user_role="PASSENGER")
        p = Passenger.objects.create(user=u)
        group = service.join_group(group, p)
    assert group.group_status == GroupStatus.FULL

    # Set ride to MATCHED and dispatch group
    ride_with_leg.status = RideStatus.MATCHED
    ride_with_leg.save()
    group = service.dispatch_group(group)
    assert group.group_status == GroupStatus.DISPATCHED

    # Set ride to COMPLETED
    ride_with_leg.status = RideStatus.COMPLETED
    ride_with_leg.save()

    # Create payment (use fixture payment_method)
    payment = Payment.objects.create(
        ride=ride_with_leg,
        payer=passenger,
        method=payment_method,
        amount=ride_with_leg.fare_amount,
        status=PaymentStatus.COMPLETED,
    )

    service = RideService()
    shares = service.split_fare(group, payment)

    # Verify creator's share is correct
    leg = ride_with_leg.legs.get(leg_no=1)
    calc = FareCalculator(jeepney_mode)
    breakdown = calc.compute(
        distance_km=leg.distance_km,
        is_pakyawan=True,
        surge_multiplier=leg.surge_multiplier,
    )

    # Only creator's share is created (no membership tracking for joined passengers yet)
    assert len(shares) == 1
    assert shares[0].passenger == group.ride.passenger
    assert shares[0].share_amount == breakdown.passenger_share
    assert shares[0].passenger_count == group.matched_seats
    assert shares[0].group == group
    assert shares[0].payment == payment
    assert group.group_status == GroupStatus.COMPLETED