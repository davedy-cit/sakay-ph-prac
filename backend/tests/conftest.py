"""
Shared pytest fixtures for all test modules.
"""
import pytest
from decimal import Decimal
from uuid import uuid4
from datetime import date, timedelta

from apps.accounts.models import User, Driver, Passenger, Vehicle, LGUUnit, Accreditation
from apps.rides.models import RideModeLookup, Location, Ride, RideLeg
from apps.payments.models import Payment, Wallet, WalletTxn, Receipt, PaymentMethodLookup, FareShare
from apps.rides.models import PakyawanGroup
from apps.safety.models import SOSAlert, SOSNotification, TrustedContact
from apps.rides.services import (
    MatchingEngine,
    RideService,
    FareCalculator,
    cache_driver_location,
)


# ── Ride modes are created via data migration (rides.0008_populate_ride_modes)
# No fixture needed for tricycle_mode in most tests, but some unit tests create their own


@pytest.fixture
def tricycle_mode(db):
    """Create or get the TRICYCLE ride mode for testing."""
    mode, _ = RideModeLookup.objects.get_or_create(
        mode_code="TRICYCLE",
        defaults={
            "mode_name": "Tricycle",
            "base_fare": Decimal("25.00"),
            "per_km_rate": Decimal("12.00"),
            "seat_capacity": 3,
            "is_shared": False,
            "booking_fee": Decimal("3.00"),
        },
    )
    return mode


@pytest.fixture
def tricycle(db, tricycle_mode):
    """Alias for tricycle_mode for backward compatibility."""
    return tricycle_mode


@pytest.fixture
def jeepney_mode(db):
    """Create or get the JEEPNEY ride mode for testing."""
    mode, _ = RideModeLookup.objects.get_or_create(
        mode_code="JEEPNEY",
        defaults={
            "mode_name": "Jeepney",
            "base_fare": Decimal("13.00"),
            "per_km_rate": Decimal("2.50"),
            "seat_capacity": 20,
            "is_shared": True,
            "booking_fee": Decimal("3.00"),
        },
    )
    return mode


@pytest.fixture
def jeepney(db, jeepney_mode):
    """Alias for jeepney_mode for backward compatibility."""
    return jeepney_mode


@pytest.fixture
def uvexpress_mode(db):
    """Create or get the UV_EXPRESS ride mode for testing."""
    mode, _ = RideModeLookup.objects.get_or_create(
        mode_code="UV_EXPRESS",
        defaults={
            "mode_name": "UV Express",
            "base_fare": Decimal("50.00"),
            "per_km_rate": Decimal("8.00"),
            "seat_capacity": 10,
            "is_shared": False,
            "booking_fee": Decimal("3.00"),
        },
    )
    return mode


@pytest.fixture
def passenger_user(db):
    """Create a test passenger user (without profile)."""
    return User.objects.create_user(
        phone="09171234567",
        password="sakay-test-1234",
        full_name="Test Passenger",
        user_role="PASSENGER",
    )


@pytest.fixture
def passenger(db, passenger_user):
    """Create a test passenger user with profile."""
    return Passenger.objects.create(
        user=passenger_user,
        home_address="123 Test St, Barangay Poblacion, Cabuyao, Laguna",
        gcash_number="09171234567",
    )


@pytest.fixture
def passenger2(db):
    """Create a second test passenger user with profile."""
    user = User.objects.create_user(
        phone="09170000002",
        password="sakay-test-1234",
        full_name="Test Passenger 2",
        user_role="PASSENGER",
    )
    return Passenger.objects.create(
        user=user,
        home_address="456 Test Ave, Barangay Uno, Cabuyao, Laguna",
        gcash_number="09170000002",
    )


@pytest.fixture
def passenger3(db):
    """Create a third test passenger user with profile."""
    user = User.objects.create_user(
        phone="09170000003",
        password="sakay-test-1234",
        full_name="Test Passenger 3",
        user_role="PASSENGER",
    )
    return Passenger.objects.create(
        user=user,
        home_address="789 Test Blvd, Barangay Dos, Cabuyao, Laguna",
        gcash_number="09170000003",
    )


@pytest.fixture
def driver_user(db):
    """Create a test driver user (without profile)."""
    return User.objects.create_user(
        phone="09171112222",
        password="sakay-test-1234",
        full_name="Test Driver",
        user_role="DRIVER",
    )


@pytest.fixture
def driver(db, driver_user):
    """Create a test driver user with profile (no vehicle by default)."""
    driver = Driver.objects.create(
        user=driver_user,
        license_number="N01-00-000001",
        accreditation_status="VERIFIED",
        is_online=True,
    )
    return driver


@pytest.fixture
def driver_with_vehicle(db, driver, tricycle_mode):
    """Create a test driver with a vehicle."""
    Vehicle.objects.create(
        driver=driver,
        mode=tricycle_mode,
        plate_number="ABC 1234",
        model="Honda TMX",
        capacity=3,
    )
    return driver


@pytest.fixture
def offline_driver(db, tricycle_mode):
    """Create an offline driver for testing."""
    user = User.objects.create_user(
        phone="09173334444",
        password="sakay-test-1234",
        full_name="Offline Driver",
        user_role="DRIVER",
    )
    driver = Driver.objects.create(
        user=user,
        license_number="N01-00-000002",
        accreditation_status="VERIFIED",
        is_online=False,
    )
    Vehicle.objects.create(
        driver=driver,
        mode=tricycle_mode,
        plate_number="OFF 0001",
        model="Honda TMX",
        capacity=3,
    )
    return driver


@pytest.fixture
def online_driver(db, driver_with_vehicle, tricycle_mode):
    """Driver with vehicle, online, verified, cached location near Cabuyao."""
    driver_with_vehicle.is_online = True
    driver_with_vehicle.accreditation_status = "VERIFIED"
    driver_with_vehicle.save()

    # Cache location: Cabuyao city hall area
    cache_driver_location(str(driver_with_vehicle.user_id), Decimal("14.2764"), Decimal("121.1245"))
    return driver_with_vehicle


@pytest.fixture
def faraway_driver(db, tricycle_mode):
    """Driver 50 km away — outside radius."""
    user = User.objects.create_user(
        phone="09175556666",
        password="testpass123",
        full_name="Faraway Driver",
        user_role="DRIVER",
    )
    driver = Driver.objects.create(
        user=user,
        license_number="N01-00-000003",
        accreditation_status="VERIFIED",
        is_online=True,
    )
    Vehicle.objects.create(
        driver=driver,
        mode=tricycle_mode,
        plate_number="FAR 0001",
        model="Honda TMX",
        capacity=3,
    )
    # Cache location: Manila (~50km from Cabuyao)
    cache_driver_location(str(driver.user_id), Decimal("14.5995"), Decimal("120.9842"))
    return driver


@pytest.fixture
def driver_no_vehicle(db):
    """Driver without a vehicle."""
    user = User.objects.create_user(
        phone="09177778888",
        password="testpass123",
        full_name="No Vehicle Driver",
        user_role="DRIVER",
    )
    driver = Driver.objects.create(
        user=user,
        license_number="N01-00-000004",
        accreditation_status="VERIFIED",
        is_online=True,
    )
    return driver


@pytest.fixture
def lgu_unit(db):
    """Create a test LGU unit."""
    return LGUUnit.objects.create(
        lgu_code="CAB-LAG",
        lgu_name="City of Cabuyao",
        province="Laguna",
        region="CALABARZON",
    )


@pytest.fixture
def lgu(db, lgu_unit):
    """Alias for lgu_unit for backward compatibility."""
    return lgu_unit


@pytest.fixture
def accreditation(db, driver, lgu_unit):
    """Create a test accreditation."""
    return Accreditation.objects.create(
        driver=driver,
        lgu=lgu_unit,
        badge_no="BADGE-001",
        status="VERIFIED",
        expiry_date=date.today() + timedelta(days=365),
    )


@pytest.fixture
def location_cabuyao(db):
    """Create a test location in Cabuyao."""
    return Location.objects.create(
        street="City Hall Road",
        barangay="Poblacion",
        city="Cabuyao",
        province="Laguna",
        latitude=Decimal("14.2764"),
        longitude=Decimal("121.1245"),
    )


@pytest.fixture
def location_binan(db):
    """Create a test location in Biñan."""
    return Location.objects.create(
        street="National Highway",
        barangay="Poblacion",
        city="Biñan",
        province="Laguna",
        latitude=Decimal("14.3333"),
        longitude=Decimal("121.0833"),
    )


@pytest.fixture
def locations(db, location_cabuyao, location_binan):
    """Create multiple test locations for ride tests.

    Returns a tuple of (home, market, other) locations.
    """
    # Create a third location for testing
    other = Location.objects.create(
        street="Other Street",
        barangay="Other Barangay",
        city="Calamba",
        province="Laguna",
        latitude=Decimal("14.2117"),
        longitude=Decimal("121.1653"),
    )
    return (location_cabuyao, location_binan, other)


@pytest.fixture
def ride(db, passenger, tricycle_mode, location_cabuyao, location_binan):
    """Create a test ride with two legs (for chain tests)."""
    ride = Ride.objects.create(
        passenger=passenger,
        mode=tricycle_mode,
        pickup_location=location_cabuyao,
        dropoff_location=location_binan,
        status="REQUESTED",
    )
    # Create two legs for chain tests with fares that sum to 60.00
    # (22.00 + 38.00 = 60.00) to match test expectations
    RideLeg.objects.create(
        ride=ride,
        leg_no=1,
        mode=tricycle_mode,
        origin_location=location_cabuyao,
        dest_location=location_binan,
        fare=Decimal("22.00"),
        status="REQUESTED",
    )
    RideLeg.objects.create(
        ride=ride,
        leg_no=2,
        mode=tricycle_mode,
        origin_location=location_binan,
        dest_location=location_cabuyao,
        fare=Decimal("38.00"),
        status="REQUESTED",
    )
    # Update chain flags (leg_count, is_trip_chain)
    ride.recompute_chain_flags()
    return ride


@pytest.fixture
def ride_leg(db, ride, tricycle_mode, location_cabuyao, location_binan):
    """Create a test ride leg (leg 1 of the ride)."""
    return ride.legs.get(leg_no=1)


@pytest.fixture
def payment_method(db):
    """Create or get payment method."""
    method, _ = PaymentMethodLookup.objects.get_or_create(
        method_code="CASH",
        defaults={"method_name": "Cash"},
    )
    return method


@pytest.fixture
def cash(db):
    """Create or get CASH payment method."""
    method, _ = PaymentMethodLookup.objects.get_or_create(
        method_code="CASH",
        defaults={"method_name": "Cash"},
    )
    return method


@pytest.fixture
def gcash(db):
    """Create or get GCASH payment method."""
    method, _ = PaymentMethodLookup.objects.get_or_create(
        method_code="GCASH",
        defaults={"method_name": "GCash"},
    )
    return method


@pytest.fixture
def payment(db, ride, payment_method):
    """Create a test payment."""
    return Payment.objects.create(
        ride=ride,
        method=payment_method,
        amount=Decimal("100.00"),
        status="COMPLETED",
    )


@pytest.fixture
def wallet(db, passenger):
    """Create a test wallet."""
    return Wallet.objects.create(passenger=passenger, balance=Decimal("500.00"))


@pytest.fixture
def trusted_contact(db, passenger):
    """Create a trusted contact."""
    return TrustedContact.objects.create(
        passenger=passenger,
        contact_name="Emergency Contact",
        mobile="09181234567",
    )


@pytest.fixture
def sos_alert(db, ride, passenger, location_cabuyao):
    """Create an SOS alert."""
    return SOSAlert.objects.create(
        ride=ride,
        triggered_by=passenger.user,
        trigger_location=location_cabuyao,
        status="OPEN",
    )


@pytest.fixture
def engine():
    """Create a MatchingEngine instance for testing."""
    return MatchingEngine()


@pytest.fixture
def service():
    """Create a RideService instance for testing."""
    return RideService()


@pytest.fixture
def ride_with_leg(db, passenger, jeepney_mode, location_cabuyao, location_binan):
    """Create a ride with one leg in REQUESTED status for Pakyawan tests."""
    calc = FareCalculator(jeepney_mode)
    breakdown = calc.compute(
        distance_km=Decimal("5.00"),
        is_pakyawan=True,
        surge_multiplier=Decimal("1.00"),
    )
    actual_fare = breakdown.leg_fare

    ride = Ride.objects.create(
        passenger=passenger,
        pickup_location=location_cabuyao,
        dropoff_location=location_binan,
        mode=jeepney_mode,
        status="REQUESTED",
        fare_amount=actual_fare,
        is_trip_chain=False,
        leg_count=1,
    )

    leg = RideLeg.objects.create(
        ride=ride,
        leg_no=1,
        mode=jeepney_mode,
        origin_location=location_cabuyao,
        dest_location=location_binan,
        distance_km=Decimal("5.00"),
        fare=actual_fare,
        surge_multiplier=Decimal("1.00"),
        is_pakyawan=False,
        status="REQUESTED",
    )
    return ride