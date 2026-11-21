"""Ride chain (Isang Biyahe) unit tests — multi-leg booking, totals, matching."""

from decimal import Decimal

import pytest

from apps.accounts.models import User, Passenger, Driver, Vehicle
from apps.rides.models import RideModeLookup
from apps.rides.services import RideService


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