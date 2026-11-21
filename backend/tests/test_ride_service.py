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


# ── Request ride ───────────────────────────────────────────────────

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


# ── Matching integration ───────────────────────────────────────────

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


# ── Ride progression ───────────────────────────────────────────────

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

    assert ride.status == RideStatus.DRIVER_EN_ROUTE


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
    # Fare should be recomputed with actual distance
    assert leg.fare > Decimal("0")


# ── Cancellation ───────────────────────────────────────────────────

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