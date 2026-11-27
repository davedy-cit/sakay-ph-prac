"""
Shared pytest fixtures for all test modules.
"""
import pytest
from decimal import Decimal
from apps.rides.models import RideModeLookup
from apps.core.enums import RideMode


# Session-scoped fixture for ride modes - creates once per test session
@pytest.fixture(autouse=True, scope="session")
def create_ride_modes(django_db_setup, django_db_blocker):
    """Create ride mode lookup data for all tests."""
    with django_db_blocker.unblock():
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.CAR,
            defaults={"mode_name": "Car", "base_fare": Decimal("40.00"), "per_km_rate": Decimal("13.50"), "seat_capacity": 4, "is_shared": False, "booking_fee": Decimal("3.00")}
        )
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.JEEPNEY,
            defaults={"mode_name": "Jeepney", "base_fare": Decimal("12.00"), "per_km_rate": Decimal("2.50"), "seat_capacity": 20, "is_shared": True, "booking_fee": Decimal("3.00")}
        )
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.TRICYCLE,
            defaults={"mode_name": "Tricycle", "base_fare": Decimal("20.00"), "per_km_rate": Decimal("8.00"), "seat_capacity": 3, "is_shared": False, "booking_fee": Decimal("3.00")}
        )