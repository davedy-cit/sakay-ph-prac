"""
Tests for Driver Payout feature.
"""
import pytest
from decimal import Decimal
from rest_framework.test import APIClient
from rest_framework import status
from apps.payments.models import DriverPayout, PaymentMethodLookup
from apps.rides.models import Ride, RideStatus, RideLeg, Location, RideModeLookup
from apps.accounts.models import User, Passenger, Driver
from apps.core.enums import UserRole, PaymentMethod, PayoutStatus, RideMode, RideStatus
from apps.payments.services import PayoutService, GatewayAdapter


pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def driver_user():
    user = User.objects.create(
        phone="09181234567", full_name="Driver One", user_role=UserRole.DRIVER
    )
    driver = Driver.objects.create(
        user=user, license_number="LIC123", accreditation_status="VERIFIED", is_online=True
    )
    return user, driver


@pytest.fixture
def passenger_user():
    user = User.objects.create(
        phone="09171234567", full_name="Passenger One", user_role=UserRole.PASSENGER
    )
    passenger = Passenger.objects.create(
        user=user, home_address="Home", gcash_number="09171234567"
    )
    return user, passenger


@pytest.fixture
def completed_ride(driver_user, passenger_user):
    driver_user_obj, driver = driver_user
    passenger_user_obj, passenger = passenger_user

    origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
    dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
    mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)

    ride = Ride.objects.create(
        passenger=passenger, driver=driver, status=RideStatus.COMPLETED,
        mode=mode, pickup_location=origin, dropoff_location=dest,
        fare_amount=Decimal("150.00"),
    )
    RideLeg.objects.create(
        ride=ride, leg_no=1, mode=mode, origin_location=origin, dest_location=dest,
        fare=Decimal("150.00"), status=RideStatus.COMPLETED
    )
    return ride


@pytest.fixture
def gcash_method():
    return PaymentMethodLookup.objects.get_or_create(
        method_code=PaymentMethod.GCASH,
        defaults={"method_name": "GCash", "is_digital": True, "gateway_name": "GCash"}
    )[0]


class TestGatewayAdapterPayout:
    """Unit tests for gateway disbursement."""

    def test_disburse_gcash(self):
        result = GatewayAdapter.disburse(Decimal("500.00"), PaymentMethod.GCASH, "test-ref")
        assert result["success"] is True
        assert result["gateway_ref"].startswith("SIM-GCASH-PAYOUT-")

    def test_disburse_maya(self):
        result = GatewayAdapter.disburse(Decimal("500.00"), PaymentMethod.MAYA, "test-ref")
        assert result["success"] is True
        assert result["gateway_ref"].startswith("SIM-MAYA-PAYOUT-")


class TestPayoutService:
    """Unit tests for PayoutService."""

    def test_get_available_earnings(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        available = PayoutService.get_available_earnings(driver)
        # 150 * 0.9 (10% commission) = 135
        assert available == Decimal("135.00")

    def test_get_available_earnings_no_rides(self, driver_user, gcash_method):
        _, driver = driver_user
        available = PayoutService.get_available_earnings(driver)
        assert available == Decimal("0.00")

    def test_get_available_earnings_multiple_rides(self, completed_ride, driver_user, passenger_user, gcash_method):
        _, driver = driver_user
        passenger_user_obj, passenger = passenger_user

        # Add another completed ride
        origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
        dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
        mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)

        ride2 = Ride.objects.create(
            passenger=passenger, driver=driver, status=RideStatus.COMPLETED,
            mode=mode, pickup_location=origin, dropoff_location=dest,
            fare_amount=Decimal("200.00"),
        )
        RideLeg.objects.create(
            ride=ride2, leg_no=1, mode=mode, origin_location=origin, dest_location=dest,
            fare=Decimal("200.00"), status=RideStatus.COMPLETED
        )

        available = PayoutService.get_available_earnings(driver)
        # (150 + 200) * 0.9 = 315
        assert available == Decimal("315.00")

    def test_request_payout(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        assert payout.status == PayoutStatus.REQUESTED
        assert payout.amount == Decimal("100.00")
        assert payout.method.method_code == PaymentMethod.GCASH
        assert payout.requested_at is not None

    def test_request_payout_insufficient_earnings(self, driver_user, gcash_method):
        _, driver = driver_user
        # No completed rides, available = 0
        with pytest.raises(ValueError, match="Insufficient earnings"):
            PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

    def test_request_payout_partial(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        # Available = 135, request 100
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)
        assert payout.amount == Decimal("100.00")

        # Second request for remaining
        payout2 = PayoutService.request_payout(driver, Decimal("35.00"), PaymentMethod.GCASH)
        assert payout2.amount == Decimal("35.00")

        # Third request should fail (insufficient)
        with pytest.raises(ValueError, match="Insufficient earnings"):
            PayoutService.request_payout(driver, Decimal("1.00"), PaymentMethod.GCASH)

    def test_process_payout(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        processed = PayoutService.process_payout(payout)

        assert processed.status == PayoutStatus.PAID
        assert processed.gateway_ref.startswith("SIM-GCASH-PAYOUT-")
        assert processed.paid_at is not None

    def test_process_payout_not_requested(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)
        # Manually change status
        payout.status = PayoutStatus.PAID
        payout.save()

        with pytest.raises(ValueError, match="Only REQUESTED payouts can be processed"):
            PayoutService.process_payout(payout)

    def test_process_payout_already_paid(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)
        payout = PayoutService.process_payout(payout)

        # Try to process again
        with pytest.raises(ValueError, match="Only REQUESTED payouts can be processed"):
            PayoutService.process_payout(payout)

    def test_get_payout_history(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)
        PayoutService.request_payout(driver, Decimal("35.00"), PaymentMethod.MAYA)

        history = PayoutService.get_payout_history(driver)
        assert history.count() == 2


class TestDriverPayoutAPI:
    """API tests for driver payout endpoints."""

    def test_request_payout(self, api_client, completed_ride, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/payouts/request/"
        data = {"amount": "100.00", "method_code": "GCASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "REQUESTED"
        assert response.data["amount"] == "100.00"
        assert response.data["method_name"] == "GCash"

    def test_request_payout_insufficient(self, api_client, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/payouts/request/"
        data = {"amount": "100.00", "method_code": "GCASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Insufficient earnings" in str(response.data)

    def test_request_payout_passenger_forbidden(self, api_client, passenger_user, gcash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/payouts/request/"
        data = {"amount": "100.00", "method_code": "GCASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_list_my_payouts(self, api_client, completed_ride, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        # Create a payout first
        PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        url = "/api/payments/payouts/my/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1
        assert response.data[0]["status"] == "REQUESTED"

    def test_list_my_payouts_empty(self, api_client, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/payouts/my/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 0

    def test_get_payout_detail(self, api_client, completed_ride, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        url = f"/api/payments/payouts/{payout.id}/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(payout.id)
        assert response.data["amount"] == "100.00"

    def test_admin_list_all_payouts(self, api_client, completed_ride, driver_user, gcash_method):
        # Create admin user
        admin_user = User.objects.create(
            phone="09190000000", full_name="Admin", user_role=UserRole.ADMIN, is_staff=True, is_superuser=True
        )
        api_client.force_authenticate(user=admin_user)

        _, driver = driver_user
        PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        url = "/api/payments/payouts/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1

    def test_admin_process_payout(self, api_client, completed_ride, driver_user, gcash_method):
        # Create admin user
        admin_user = User.objects.create(
            phone="09190000000", full_name="Admin", user_role=UserRole.ADMIN, is_staff=True, is_superuser=True
        )
        api_client.force_authenticate(user=admin_user)

        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        url = f"/api/payments/payouts/{payout.id}/process/"
        response = api_client.patch(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "PAID"
        assert response.data["gateway_ref"].startswith("SIM-GCASH-PAYOUT-")

    def test_admin_complete_payout(self, api_client, completed_ride, driver_user, gcash_method):
        admin_user = User.objects.create(
            phone="09190000000", full_name="Admin", user_role=UserRole.ADMIN, is_staff=True, is_superuser=True
        )
        api_client.force_authenticate(user=admin_user)

        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)
        # First process it
        payout.status = PayoutStatus.PROCESSING
        payout.save()

        url = f"/api/payments/payouts/{payout.id}/complete/"
        response = api_client.patch(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "PAID"
        assert response.data["paid_at"] is not None

    def test_admin_complete_payout_not_processing(self, api_client, completed_ride, driver_user, gcash_method):
        admin_user = User.objects.create(
            phone="09190000000", full_name="Admin", user_role=UserRole.ADMIN, is_staff=True, is_superuser=True
        )
        api_client.force_authenticate(user=admin_user)

        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)
        # Don't process, try to complete directly

        url = f"/api/payments/payouts/{payout.id}/complete/"
        response = api_client.patch(url)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Only PROCESSING payouts can be completed" in str(response.data)

    def test_admin_fail_payout(self, api_client, completed_ride, driver_user, gcash_method):
        admin_user = User.objects.create(
            phone="09190000000", full_name="Admin", user_role=UserRole.ADMIN, is_staff=True, is_superuser=True
        )
        api_client.force_authenticate(user=admin_user)

        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        url = f"/api/payments/payouts/{payout.id}/fail/"
        response = api_client.patch(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "FAILED"

    def test_driver_cannot_access_admin_endpoints(self, api_client, completed_ride, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        # Try to access admin list
        url = "/api/payments/payouts/"
        response = api_client.get(url)
        assert response.status_code == status.HTTP_200_OK  # Driver can see their own
        # But only their own (filtered by get_queryset)
        assert len(response.data) == 1

        # Try to process
        url = f"/api/payments/payouts/{payout.id}/process/"
        response = api_client.patch(url)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_unauthenticated_cannot_access(self, api_client, gcash_method):
        url = "/api/payments/payouts/my/"
        response = api_client.get(url)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED