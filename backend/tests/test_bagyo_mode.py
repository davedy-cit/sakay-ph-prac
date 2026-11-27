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


# Ensure database is set up for all tests in this module
pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def authenticated_client():
    """Create an authenticated API client."""
    user = User.objects.create(phone="09179999999", full_name="Test Admin", user_role="PASSENGER")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def lgu_unit():
    return LGUUnit.objects.create(lgu_code="MNL", lgu_name="Manila", region="NCR", province="NCR")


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

    def test_list_surge_periods(self, authenticated_client, surge_period, global_surge_period):
        url = reverse("surge-period-list")
        response = authenticated_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        assert len(results) >= 2

    def test_create_surge_period(self, authenticated_client, lgu_unit):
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
        response = authenticated_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["surge_label"] == "Test Surge"
        assert response.data["multiplier"] == "1.30"

    def test_create_surge_period_invalid_multiplier(self, authenticated_client):
        url = reverse("surge-period-list")
        now = timezone.now()
        data = {
            "surge_label": "Test Surge",
            "trigger_type": "DEMAND",
            "multiplier": "0.90",  # Invalid: < 1.00
            "starts_at": (now - timezone.timedelta(hours=1)).isoformat(),
            "ends_at": (now + timezone.timedelta(hours=3)).isoformat(),
        }
        response = authenticated_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_surge_period_invalid_time_order(self, authenticated_client):
        url = reverse("surge-period-list")
        now = timezone.now()
        data = {
            "surge_label": "Test Surge",
            "trigger_type": "DEMAND",
            "multiplier": "1.30",
            "starts_at": (now + timezone.timedelta(hours=3)).isoformat(),  # starts after ends
            "ends_at": (now - timezone.timedelta(hours=1)).isoformat(),
        }
        response = authenticated_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_deactivate_surge_period(self, authenticated_client, surge_period):
        url = reverse("surge-period-detail", kwargs={"pk": surge_period.id})
        response = authenticated_client.delete(url)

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

    def test_get_active_surge_future(self, api_client):
        """Future surge should not be returned."""
        now = timezone.now()
        SurgePeriod.objects.create(
            lgu=None,
            surge_label="Future Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("2.00"),
            starts_at=now + timezone.timedelta(days=1),
            ends_at=now + timezone.timedelta(days=2),
            is_active=True,
        )

        url = reverse("active-surge")
        response = api_client.get(url, {"lat": "14.5995", "lng": "120.9842"})

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_active_surge_inactive(self, api_client):
        """Inactive surge should not be returned."""
        now = timezone.now()
        SurgePeriod.objects.create(
            lgu=None,
            surge_label="Inactive Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("2.00"),
            starts_at=now - timezone.timedelta(hours=1),
            ends_at=now + timezone.timedelta(hours=3),
            is_active=False,
        )

        url = reverse("active-surge")
        response = api_client.get(url, {"lat": "14.5995", "lng": "120.9842"})

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_active_surge_missing_params(self, api_client):
        """Missing lat/lng returns 400."""
        url = reverse("active-surge")
        response = api_client.get(url, {"lat": "14.5995"})  # missing lng

        assert response.status_code == status.HTTP_400_BAD_REQUEST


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

    def test_create_surge_period_no_lgu(self):
        """Global surge (no LGU) should work."""
        now = timezone.now()
        surge = SurgeService.create_surge_period(
            surge_label="Global Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("1.25"),
            starts_at=now - timezone.timedelta(hours=1),
            ends_at=now + timezone.timedelta(hours=3),
            lgu_code=None,
        )

        assert surge.surge_label == "Global Surge"
        assert surge.multiplier == Decimal("1.25")
        assert surge.lgu is None

    def test_create_surge_period_invalid_lgu(self):
        """Invalid LGU code should raise ValueError."""
        now = timezone.now()
        with pytest.raises(ValueError, match="LGU with code INVALID not found"):
            SurgeService.create_surge_period(
                surge_label="Test Surge",
                trigger_type=SurgeTrigger.LGU_ADVISORY,
                multiplier=Decimal("1.30"),
                starts_at=now - timezone.timedelta(hours=1),
                ends_at=now + timezone.timedelta(hours=3),
                lgu_code="INVALID",
            )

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

    def test_deactivate_surge_period(self, surge_period):
        """Soft delete sets is_active=False."""
        result = SurgeService.deactivate_surge_period(surge_period.id)
        assert result is not None
        assert result.is_active is False

        surge_period.refresh_from_db()
        assert surge_period.is_active is False

    def test_deactivate_nonexistent_surge(self):
        """Deleting non-existent surge returns None."""
        import uuid
        result = SurgeService.deactivate_surge_period(uuid.uuid4())
        assert result is None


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

    def test_fare_surge_amount_calculation(self):
        """Verify surge_amount = leg_fare - subtotal."""
        mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)
        calc = FareCalculator(mode)

        breakdown = calc.compute(
            distance_km=Decimal("5.00"),
            surge_multiplier=Decimal("1.30"),
        )

        assert breakdown.surge_amount == (breakdown.leg_fare - breakdown.subtotal).quantize(Decimal("0.01"))
        assert breakdown.surge_multiplier == Decimal("1.30")


class TestRideCreationWithSurge:
    """Test ride creation applies surge from service."""

    def test_request_ride_applies_surge(self):
        """Integration: ride creation should use active surge for pickup location."""
        # Create users
        p_user = User.objects.create(phone="09171111111", full_name="Passenger", user_role="PASSENGER")
        passenger = Passenger.objects.create(user=p_user, home_address="Home", gcash_number="09171111111")

        d_user = User.objects.create(phone="09181111111", full_name="Driver", user_role="DRIVER")
        driver = Driver.objects.create(user=d_user, license_number="LIC123", accreditation_status="VERIFIED", is_online=True)

        # Create global surge
        now = timezone.now()
        surge = SurgePeriod.objects.create(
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
        assert leg.surge == surge

    def test_request_ride_no_surge(self):
        """Ride creation without active surge uses 1.00."""
        # Create users
        p_user = User.objects.create(phone="09172222222", full_name="Passenger2", user_role="PASSENGER")
        passenger = Passenger.objects.create(user=p_user, home_address="Home", gcash_number="09172222222")

        # Request ride via service (no surge active)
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

        # Check surge is default
        assert ride.surge_multiplier == Decimal("1.00")
        leg = ride.legs.first()
        assert leg.surge_multiplier == Decimal("1.00")
        assert leg.surge is None

    def test_preview_fare_includes_surge(self):
        """Fare preview should include active surge multiplier."""
        # Create global surge
        now = timezone.now()
        SurgePeriod.objects.create(
            lgu=None,
            surge_label="Preview Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("1.25"),
            starts_at=now - timezone.timedelta(hours=1),
            ends_at=now + timezone.timedelta(hours=3),
            is_active=True,
        )

        service = RideService()
        mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)

        preview = service.preview_fare(
            pickup_lat=Decimal("14.5995"),
            pickup_lng=Decimal("120.9842"),
            dropoff_lat=Decimal("14.5547"),
            dropoff_lng=Decimal("121.0244"),
            mode=mode,
            is_pakyawan=False,
        )

        assert preview.surge_multiplier == Decimal("1.25")
        assert preview.fare_breakdown.surge_multiplier == Decimal("1.25")
        assert preview.fare_breakdown.surge_amount > Decimal("0.00")

    def test_request_ride_chain_applies_surge_per_leg(self):
        """Each leg in a chain can have its own surge."""
        # Create users
        p_user = User.objects.create(phone="09173333333", full_name="Passenger3", user_role="PASSENGER")
        passenger = Passenger.objects.create(user=p_user, home_address="Home", gcash_number="09173333333")

        # Create surge for first leg location
        now = timezone.now()
        SurgePeriod.objects.create(
            lgu=None,
            surge_label="Leg 1 Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("1.50"),
            starts_at=now - timezone.timedelta(hours=1),
            ends_at=now + timezone.timedelta(hours=3),
            is_active=True,
        )

        service = RideService()

        # Create chain with surge for first leg only
        ride = service.request_ride_chain(
            passenger=passenger,
            legs_data=[
                {
                    "leg_no": 1,
                    "mode_code": "CAR",
                    "origin_lat": "14.5995",
                    "origin_lng": "120.9842",
                    "dest_lat": "14.5547",
                    "dest_lng": "121.0244",
                    "surge_multiplier": "1.50",
                    "is_pakyawan": False,
                },
                {
                    "leg_no": 2,
                    "mode_code": "TRICYCLE",
                    "origin_lat": "14.5547",
                    "origin_lng": "121.0244",
                    "dest_lat": "14.5000",
                    "dest_lng": "121.0500",
                    "surge_multiplier": "1.00",
                    "is_pakyawan": False,
                },
            ],
            payment_method_code="CASH",
        )

        leg1 = ride.legs.get(leg_no=1)
        leg2 = ride.legs.get(leg_no=2)

        assert leg1.surge_multiplier == Decimal("1.50")
        assert leg2.surge_multiplier == Decimal("1.00")
        # First leg should have surge FK set
        assert leg1.surge is not None
        assert leg1.surge.multiplier == Decimal("1.50")
        # Second leg should not have surge (or have default)
        # Note: request_ride_chain uses the surge_multiplier from input, not lookup

    def test_surge_snapshot_recorded_on_leg(self):
        """Surge multiplier and surge FK are snapshotted on the leg at booking."""
        p_user = User.objects.create(phone="09174444444", full_name="Passenger4", user_role="PASSENGER")
        passenger = Passenger.objects.create(user=p_user, home_address="Home", gcash_number="09174444444")

        now = timezone.now()
        surge = SurgePeriod.objects.create(
            lgu=None,
            surge_label="Snapshot Surge",
            trigger_type=SurgeTrigger.DEMAND,
            multiplier=Decimal("2.00"),
            starts_at=now - timezone.timedelta(hours=1),
            ends_at=now + timezone.timedelta(hours=3),
            is_active=True,
        )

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

        leg = ride.legs.first()

        # Verify surge is recorded on leg
        assert leg.surge_multiplier == Decimal("2.00")
        assert leg.surge == surge
        assert leg.surge_id == surge.id

        # Even if we deactivate the surge period later, the leg still has the snapshot
        surge.is_active = False
        surge.save(update_fields=["is_active"])

        leg.refresh_from_db()
        assert leg.surge_multiplier == Decimal("2.00")  # Still recorded
        assert leg.surge == surge  # FK still points to the period