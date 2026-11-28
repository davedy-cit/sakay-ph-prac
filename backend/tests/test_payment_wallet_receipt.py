"""
Tests for Payment, Wallet and Receipt feature.
"""
import pytest
from decimal import Decimal
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
from apps.payments.models import (
    PaymentMethodLookup, Wallet, Payment, Receipt, FareShare, WalletTxn
)
from apps.rides.models import Ride, RideStatus, RideLeg, Location, RideModeLookup, PakyawanGroup
from apps.accounts.models import User, Passenger, Driver
from apps.core.enums import UserRole, PaymentMethod, PaymentStatus, TxnType, RideMode, RideStatus
from apps.payments.services import WalletService, PaymentService, ReceiptService, GatewayAdapter


# Ensure database is set up for all tests in this module
pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    return APIClient()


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
def driver_user():
    user = User.objects.create(
        phone="09181234567", full_name="Driver One", user_role=UserRole.DRIVER
    )
    driver = Driver.objects.create(
        user=user, license_number="LIC123", accreditation_status="VERIFIED", is_online=True
    )
    return user, driver


@pytest.fixture
def completed_ride(passenger_user, driver_user):
    _, passenger = passenger_user
    _, driver = driver_user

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


@pytest.fixture
def cash_method():
    return PaymentMethodLookup.objects.get_or_create(
        method_code=PaymentMethod.CASH,
        defaults={"method_name": "Cash", "is_digital": False}
    )[0]


@pytest.fixture
def dummy_ride(passenger_user, driver_user):
    """Create a minimal ride for testing wallet operations."""
    _, passenger = passenger_user
    _, driver = driver_user

    origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
    dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
    mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)

    ride = Ride.objects.create(
        passenger=passenger, driver=driver, status=RideStatus.COMPLETED,
        mode=mode, pickup_location=origin, dropoff_location=dest,
        fare_amount=Decimal("100.00"),
    )
    return ride


class TestGatewayAdapter:
    """Unit tests for simulated gateway."""

    def test_charge_cash(self):
        result = GatewayAdapter.charge(Decimal("100.00"), PaymentMethod.CASH, "test-ref")
        assert result["success"] is True
        assert result["gateway_ref"].startswith("SIM-CASH-")

    def test_charge_gcash(self):
        result = GatewayAdapter.charge(Decimal("100.00"), PaymentMethod.GCASH, "test-ref")
        assert result["success"] is True
        assert result["gateway_ref"].startswith("SIM-GCASH-")


class TestWalletService:
    """Unit tests for WalletService."""

    def test_get_or_create_wallet(self, passenger_user):
        _, passenger = passenger_user
        wallet = WalletService.get_or_create_wallet(passenger)
        assert wallet.balance == Decimal("0.00")
        assert wallet.currency == "PHP"

        # Second call returns same wallet
        wallet2 = WalletService.get_or_create_wallet(passenger)
        assert wallet2.id == wallet.id

    def test_top_up(self, passenger_user):
        _, passenger = passenger_user
        txn = WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        assert txn.txn_type == TxnType.TOPUP
        assert txn.amount == Decimal("500.00")
        assert txn.balance_after == Decimal("500.00")

        passenger.wallet.refresh_from_db()
        assert passenger.wallet.balance == Decimal("500.00")

    def test_deduct(self, passenger_user, dummy_ride):
        _, passenger = passenger_user
        # First top up
        WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        # Create a dummy payment for the transaction link
        payment = Payment.objects.create(
            ride=dummy_ride,
            payer=passenger,
            method=PaymentMethodLookup.objects.get(method_code=PaymentMethod.GCASH),
            amount=Decimal("100.00"),
            status=PaymentStatus.COMPLETED,
        )

        txn = WalletService.deduct(passenger, Decimal("100.00"), payment, "SIM-TEST-123")

        assert txn.txn_type == TxnType.DEDUCT
        assert txn.amount == Decimal("100.00")
        assert txn.balance_after == Decimal("400.00")

        passenger.wallet.refresh_from_db()
        assert passenger.wallet.balance == Decimal("400.00")

    def test_deduct_insufficient_balance(self, passenger_user, dummy_ride):
        _, passenger = passenger_user
        WalletService.top_up(passenger, Decimal("50.00"), PaymentMethod.GCASH)

        payment = Payment.objects.create(
            ride=dummy_ride, payer=passenger,
            method=PaymentMethodLookup.objects.get(method_code=PaymentMethod.GCASH),
            amount=Decimal("100.00"), status=PaymentStatus.COMPLETED,
        )

        with pytest.raises(ValueError, match="Insufficient balance"):
            WalletService.deduct(passenger, Decimal("100.00"), payment, "SIM-TEST-123")

    def test_refund(self, passenger_user, dummy_ride):
        _, passenger = passenger_user
        WalletService.top_up(passenger, Decimal("100.00"), PaymentMethod.GCASH)

        payment = Payment.objects.create(
            ride=dummy_ride, payer=passenger,
            method=PaymentMethodLookup.objects.get(method_code=PaymentMethod.GCASH),
            amount=Decimal("50.00"), status=PaymentStatus.COMPLETED,
        )

        txn = WalletService.refund(passenger, Decimal("50.00"), payment, "SIM-REFUND-123")

        assert txn.txn_type == TxnType.REFUND
        assert txn.amount == Decimal("50.00")
        assert txn.balance_after == Decimal("150.00")

        passenger.wallet.refresh_from_db()
        assert passenger.wallet.balance == Decimal("150.00")


class TestPaymentService:
    """Unit tests for PaymentService."""

    def test_process_cash_payment(self, completed_ride, passenger_user, cash_method):
        _, passenger = passenger_user
        payment = PaymentService.process_payment(completed_ride, PaymentMethod.CASH, passenger)

        assert payment.status == PaymentStatus.COMPLETED
        assert payment.method.method_code == PaymentMethod.CASH
        assert payment.amount == completed_ride.fare_amount
        assert payment.gateway_ref.startswith("SIM-CASH-")

        # Receipt should be issued
        assert hasattr(payment, "receipt")
        assert payment.receipt.total_amount == completed_ride.fare_amount

    def test_process_gcash_payment(self, completed_ride, passenger_user, gcash_method):
        _, passenger = passenger_user
        # Top up wallet first
        WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        payment = PaymentService.process_payment(completed_ride, PaymentMethod.GCASH, passenger)

        assert payment.status == PaymentStatus.COMPLETED
        assert payment.method.method_code == PaymentMethod.GCASH
        assert payment.gateway_ref.startswith("SIM-GCASH-")

        # Wallet should be deducted
        passenger.wallet.refresh_from_db()
        assert passenger.wallet.balance == Decimal("350.00")  # 500 - 150

        # Receipt issued
        assert hasattr(payment, "receipt")

    def test_split_fare_pakyawan(self, completed_ride, passenger_user, gcash_method):
        _, passenger = passenger_user
        # Top up wallet
        WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        # Create Pakyawan group with 3 additional passengers
        group = PakyawanGroup.objects.create(
            ride=completed_ride, leg_no=1, direction="Manila → Makati", max_seats=4
        )
        completed_ride.is_pakyawan = True
        completed_ride.save(update_fields=["is_pakyawan"])

        # Add 3 more passengers to the group
        other_passengers = []
        for i in range(3):
            u = User.objects.create(
                phone=f"0917123456{i}", full_name=f"Pax {i+2}", user_role=UserRole.PASSENGER
            )
            p = Passenger.objects.create(user=u, home_address="H", gcash_number=f"0917123456{i}")
            other_passengers.append(p)

        payment = PaymentService.process_payment(completed_ride, PaymentMethod.GCASH, passenger)

        # Check fare shares were created
        shares = FareShare.objects.filter(payment=payment)
        assert shares.count() >= 1  # At least the primary passenger

        # Sum should equal total
        total_shares = sum(s.share_amount for s in shares)
        assert total_shares == payment.amount


class TestReceiptService:
    """Unit tests for ReceiptService."""

    def test_issue_receipt(self, completed_ride, passenger_user, gcash_method):
        _, passenger = passenger_user
        WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        payment = PaymentService.process_payment(completed_ride, PaymentMethod.GCASH, passenger)
        receipt = ReceiptService.issue_receipt(payment)

        assert receipt.receipt_no.startswith("SKY-")
        assert receipt.total_amount == payment.amount
        assert receipt.payment == payment

        # Second call returns same receipt
        receipt2 = ReceiptService.issue_receipt(payment)
        assert receipt2.receipt_no == receipt.receipt_no


class TestWalletAPI:
    """API tests for wallet endpoints."""

    def test_get_wallet(self, api_client, passenger_user):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/wallet/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["balance"] == "0.00"
        assert response.data["currency"] == "PHP"

    def test_topup_wallet(self, api_client, passenger_user, gcash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/wallet/topup/"
        data = {"amount": "500.00", "payment_method_code": "GCASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["wallet"]["balance"] == "500.00"
        assert response.data["transaction"]["txn_type"] == "TOPUP"
        assert response.data["transaction"]["amount"] == "500.00"

    def test_wallet_transactions(self, api_client, passenger_user, gcash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        # Top up first
        WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        url = "/api/payments/wallet/transactions/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1
        assert response.data[0]["txn_type"] == "TOPUP"


class TestPaymentAPI:
    """API tests for payment endpoints."""

    def test_process_payment_cash(self, api_client, completed_ride, passenger_user, cash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/payments/"
        data = {"ride_id": str(completed_ride.id), "method_code": "CASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "COMPLETED"
        assert response.data["method_name"] == "Cash"

    def test_process_payment_gcash(self, api_client, completed_ride, passenger_user, gcash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        # Top up wallet first
        WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        url = "/api/payments/payments/"
        data = {"ride_id": str(completed_ride.id), "method_code": "GCASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "COMPLETED"
        assert response.data["method_name"] == "GCash"

    def test_get_payment_for_ride(self, api_client, completed_ride, passenger_user, cash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        # Process payment first
        PaymentService.process_payment(completed_ride, PaymentMethod.CASH, passenger)

        url = f"/api/payments/payments/ride/{completed_ride.id}/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "COMPLETED"


class TestReceiptAPI:
    """API tests for receipt endpoints."""

    def test_get_receipt_by_payment(self, api_client, completed_ride, passenger_user, cash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        payment = PaymentService.process_payment(completed_ride, PaymentMethod.CASH, passenger)

        url = f"/api/payments/receipts/payment/{payment.id}/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["receipt_no"].startswith("SKY-")
        assert response.data["total_amount"] == str(payment.amount)

    def test_get_receipt_by_number(self, api_client, completed_ride, passenger_user, cash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        payment = PaymentService.process_payment(completed_ride, PaymentMethod.CASH, passenger)
        receipt_no = payment.receipt.receipt_no

        url = f"/api/payments/receipts/{receipt_no}/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["receipt_no"] == receipt_no


class TestFareShareAPI:
    """API tests for fare share endpoints."""

    def test_get_fare_shares_by_payment(self, api_client, completed_ride, passenger_user, gcash_method):
        user, passenger = passenger_user
        api_client.force_authenticate(user=user)

        WalletService.top_up(passenger, Decimal("500.00"), PaymentMethod.GCASH)

        payment = PaymentService.process_payment(completed_ride, PaymentMethod.GCASH, passenger)

        url = f"/api/payments/fare-shares/payment/{payment.id}/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.data, list)