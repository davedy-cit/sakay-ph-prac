"""
Payment Services — domain logic for payments, wallet and receipts.

Encapsulates:
- Simulated gateway adapter (GCash/Maya)
- Wallet operations (top-up, deduct, refund) with ledger
- Payment processing (digital vs cash)
- Receipt issuance (immutable snapshot)
- Fare split for Pakyawan rides
"""
import logging
from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from django.db import transaction, models
from django.db.models import F

from apps.payments.models import (
    PaymentMethodLookup, Wallet, Payment, Receipt, FareShare, WalletTxn, DriverPayout
)
from apps.rides.models import Ride, RideStatus, PakyawanGroup
from apps.accounts.models import Passenger, Driver
from apps.core.enums import PaymentMethod, PaymentStatus, TxnType, PayoutStatus

logger = logging.getLogger(__name__)

# Simulated gateway prefix for demo
SIMULATED_GATEWAY_PREFIX = "SIM-"


class GatewayAdapter:
    """
    Simulated payment gateway adapter.

    In production, this would call GCash/Maya APIs. Here we simulate
    success/failure and return a gateway reference.
    """

    @staticmethod
    def charge(amount: Decimal, method_code: str, reference: str) -> dict:
        """
        Simulate a charge request.

        Args:
            amount: Amount to charge
            method_code: GCASH, MAYA, or CASH
            reference: Our internal reference (payment_id)

        Returns:
            Dict with 'success' (bool), 'gateway_ref' (str), 'error' (str or None)
        """
        # Simulate gateway processing delay
        # In tests, this is instant

        gateway_ref = f"{SIMULATED_GATEWAY_PREFIX}{method_code}-{reference[:8]}"

        # Simulate: CASH always succeeds (no gateway), digital has 99% success
        if method_code == PaymentMethod.CASH:
            return {"success": True, "gateway_ref": gateway_ref, "error": None}

        # For demo: always succeed. In real integration, check response.
        return {"success": True, "gateway_ref": gateway_ref, "error": None}

    @staticmethod
    def refund(gateway_ref: str, amount: Decimal) -> dict:
        """Simulate a refund request."""
        return {"success": True, "gateway_ref": f"{gateway_ref}-REFUND", "error": None}

    @staticmethod
    def disburse(amount: Decimal, method_code: str, reference: str) -> dict:
        """
        Simulate a disbursement (payout) to driver's GCash/Maya.

        Args:
            amount: Amount to disburse
            method_code: GCASH or MAYA
            reference: Our internal reference (payout_id)

        Returns:
            Dict with 'success' (bool), 'gateway_ref' (str), 'error' (str or None)
        """
        gateway_ref = f"{SIMULATED_GATEWAY_PREFIX}{method_code}-PAYOUT-{reference[:8]}"

        # For demo: always succeed. In real integration, check response.
        return {"success": True, "gateway_ref": gateway_ref, "error": None}


class WalletService:
    """Domain service for wallet operations."""

    @staticmethod
    def get_or_create_wallet(passenger: Passenger) -> Wallet:
        """Get existing wallet or create new one with zero balance."""
        wallet, created = Wallet.objects.get_or_create(
            passenger=passenger,
            defaults={"balance": Decimal("0.00"), "currency": "PHP"}
        )
        return wallet

    @staticmethod
    @transaction.atomic
    def top_up(passenger: Passenger, amount: Decimal, method_code: str) -> WalletTxn:
        """
        Top up wallet balance.

        Creates a TOPUP wallet transaction with balance_after.
        """
        if amount <= 0:
            raise ValueError("Top-up amount must be positive")

        wallet = WalletService.get_or_create_wallet(passenger)

        # Use select_for_update to prevent race conditions
        wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)

        new_balance = wallet.balance + amount
        wallet.balance = new_balance
        wallet.save(update_fields=["balance", "updated_at"])

        # Create ledger entry
        txn = WalletTxn.objects.create(
            wallet=wallet,
            payment=None,
            txn_type=TxnType.TOPUP,
            amount=amount,
            balance_after=new_balance,
            gateway_ref=f"{SIMULATED_GATEWAY_PREFIX}TOPUP-{timezone.now().strftime('%Y%m%d%H%M%S')}",
        )

        logger.info(f"Wallet {wallet.id} topped up by {amount}, new balance: {new_balance}")
        return txn

    @staticmethod
    @transaction.atomic
    def deduct(passenger: Passenger, amount: Decimal, payment: Payment, gateway_ref: str) -> WalletTxn:
        """
        Deduct from wallet for a payment.

        Uses select_for_update to prevent overdraft race condition.
        The CHECK constraint ck_wallet_balance_nonneg is the safety net.
        """
        if amount <= 0:
            raise ValueError("Deduction amount must be positive")

        wallet = Wallet.objects.select_for_update().get(passenger=passenger)

        if wallet.balance < amount:
            raise ValueError(f"Insufficient balance: {wallet.balance} < {amount}")

        new_balance = wallet.balance - amount
        wallet.balance = new_balance
        wallet.save(update_fields=["balance", "updated_at"])

        txn = WalletTxn.objects.create(
            wallet=wallet,
            payment=payment,
            txn_type=TxnType.DEDUCT,
            amount=amount,
            balance_after=new_balance,
            gateway_ref=gateway_ref,
        )

        logger.info(f"Wallet {wallet.id} deducted {amount} for payment {payment.id}, new balance: {new_balance}")
        return txn

    @staticmethod
    @transaction.atomic
    def refund(passenger: Passenger, amount: Decimal, payment: Payment, gateway_ref: str) -> WalletTxn:
        """
        Refund to wallet (e.g., cancelled ride, failed payment).
        """
        if amount <= 0:
            raise ValueError("Refund amount must be positive")

        wallet = Wallet.objects.select_for_update().get(passenger=passenger)

        new_balance = wallet.balance + amount
        wallet.balance = new_balance
        wallet.save(update_fields=["balance", "updated_at"])

        txn = WalletTxn.objects.create(
            wallet=wallet,
            payment=payment,
            txn_type=TxnType.REFUND,
            amount=amount,
            balance_after=new_balance,
            gateway_ref=gateway_ref,
        )

        logger.info(f"Wallet {wallet.id} refunded {amount}, new balance: {new_balance}")
        return txn

    @staticmethod
    def get_transactions(passenger: Passenger, limit: int = 50) -> models.QuerySet:
        """Get wallet transaction history."""
        wallet = Wallet.objects.filter(passenger=passenger).first()
        if not wallet:
            return WalletTxn.objects.none()
        return wallet.transactions.all()[:limit]


class PaymentService:
    """Domain service for payment processing."""

    @staticmethod
    @transaction.atomic
    def process_payment(ride: Ride, method_code: str, passenger: Passenger) -> Payment:
        """
        Process payment for a completed ride.

        For digital payments (GCASH/MAYA):
        - Create Payment record with PENDING status
        - Call gateway adapter
        - If success: update to COMPLETED, deduct from wallet, issue receipt
        - If failure: update to FAILED

        For cash payments:
        - Create Payment record with COMPLETED status (no gateway call)
        - No wallet deduction
        - Issue receipt
        """
        # Create payment record
        payment = Payment.objects.create(
            ride=ride,
            payer=passenger,
            method=PaymentMethodLookup.objects.get(method_code=method_code),
            wallet=passenger.wallet if method_code != PaymentMethod.CASH else None,
            amount=ride.fare_amount,
            status=PaymentStatus.PROCESSING if method_code != PaymentMethod.CASH else PaymentStatus.COMPLETED,
            paid_at=timezone.now(),
        )

        # Cash payments complete immediately
        if method_code == PaymentMethod.CASH:
            payment.gateway_ref = f"{SIMULATED_GATEWAY_PREFIX}CASH-{payment.id.hex[:8]}"
            payment.status = PaymentStatus.COMPLETED
            payment.save(update_fields=["gateway_ref", "status", "paid_at"])

            # Issue receipt
            ReceiptService.issue_receipt(payment)

            # Handle Pakyawan fare split
            if ride.is_pakyawan and ride.pakyawan_groups.exists():
                PaymentService.split_fare(payment, ride)

            logger.info(f"Cash payment {payment.id} completed for ride {ride.id}")
            return payment

        # Digital payment: call gateway
        gateway_result = GatewayAdapter.charge(
            amount=payment.amount,
            method_code=method_code,
            reference=str(payment.id)
        )

        if not gateway_result["success"]:
            payment.status = PaymentStatus.FAILED
            payment.gateway_ref = gateway_result["gateway_ref"]
            payment.save(update_fields=["status", "gateway_ref"])
            logger.warning(f"Payment {payment.id} failed: {gateway_result['error']}")
            return payment

        # Gateway success
        payment.gateway_ref = gateway_result["gateway_ref"]
        payment.status = PaymentStatus.COMPLETED
        payment.paid_at = timezone.now()
        payment.save(update_fields=["gateway_ref", "status", "paid_at"])

        # Deduct from wallet
        WalletService.deduct(passenger, payment.amount, payment, payment.gateway_ref)

        # Issue receipt
        ReceiptService.issue_receipt(payment)

        # Handle Pakyawan fare split
        if ride.is_pakyawan and ride.pakyawan_groups.exists():
            PaymentService.split_fare(payment, ride)

        logger.info(f"Digital payment {payment.id} completed for ride {ride.id}")
        return payment

    @staticmethod
    @transaction.atomic
    def split_fare(payment: Payment, ride: Ride) -> list[FareShare]:
        """
        Split fare among Pakyawan group passengers.

        Uses ROUND_HALF_UP with remainder pushed to first share
        so the sum exactly equals the total fare.
        """
        # Get the Pakyawan group for this ride (first leg)
        group = ride.pakyawan_groups.first()
        if not group:
            logger.warning(f"No Pakyawan group for ride {ride.id}")
            return []

        # Get passengers from the group - assuming reverse relation
        passengers = list(group.members.all()) if hasattr(group, 'members') else []

        # If no members relation, fall back to the ride's passenger (creator)
        if not passengers:
            passengers = [ride.passenger]

        if not passengers:
            logger.warning(f"No passengers in group {group.id} for fare split")
            return []

        total = payment.amount
        count = len(passengers)

        # Calculate base share with rounding
        base_share = (total / Decimal(count)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        shares = [base_share] * count

        # Push remainder onto first share so sum == total
        remainder = total - (base_share * count)
        shares[0] += remainder

        created_shares = []
        for passenger, share_amount in zip(passengers, shares):
            fare_share = FareShare.objects.create(
                payment=payment,
                passenger=passenger,
                group=group,
                passenger_count=count,
                share_amount=share_amount,
                is_paid=False,  # Updated when passenger pays their share
            )
            created_shares.append(fare_share)

        logger.info(f"Fare split for payment {payment.id}: {count} shares totaling {total}")
        return created_shares

    @staticmethod
    def get_payment_for_ride(ride: Ride) -> Payment | None:
        """Get payment for a ride, if any."""
        try:
            return ride.payment
        except Payment.DoesNotExist:
            return None


class ReceiptService:
    """Domain service for receipt issuance."""

    @staticmethod
    @transaction.atomic
    def issue_receipt(payment: Payment) -> Receipt:
        """
        Issue a receipt for a completed payment.

        The receipt_no is generated as SKY-YYYYMMDD-NNNN.
        total_amount is COPIED from payment (immutable snapshot).
        """
        if payment.status != PaymentStatus.COMPLETED:
            raise ValueError("Cannot issue receipt for non-completed payment")

        if hasattr(payment, "receipt"):
            return payment.receipt  # Already issued

        receipt = Receipt.objects.create(
            payment=payment,
            total_amount=payment.amount,  # Snapshot — not a join
            receipt_no=Receipt.next_receipt_no(),
            issued_at=timezone.now(),
            receipt_url="",  # In production: PDF URL or similar
        )

        logger.info(f"Receipt {receipt.receipt_no} issued for payment {payment.id}")
        return receipt

    @staticmethod
    def get_receipt_by_number(receipt_no: str) -> Receipt | None:
        """Get receipt by its human-readable number."""
        try:
            return Receipt.objects.select_related("payment__ride").get(receipt_no=receipt_no)
        except Receipt.DoesNotExist:
            return None


class PayoutService:
    """Domain service for driver payout processing."""

    @staticmethod
    @transaction.atomic
    def request_payout(driver: Driver, amount: Decimal, method_code: str) -> DriverPayout:
        """
        Create a payout request.

        Validates driver has sufficient earnings (sum of completed rides - already paid out).
        """
        # Calculate available earnings
        available = PayoutService.get_available_earnings(driver)
        if amount > available:
            raise ValueError(f"Insufficient earnings: {available} < {amount}")

        payout = DriverPayout.objects.create(
            driver=driver,
            method=PaymentMethodLookup.objects.get(method_code=method_code),
            amount=amount,
            status=PayoutStatus.REQUESTED,
            requested_at=timezone.now(),
        )

        logger.info(f"Payout {payout.id} requested by driver {driver.user_id} for {amount}")
        return payout

    @staticmethod
    @transaction.atomic
    def process_payout(payout: DriverPayout) -> DriverPayout:
        """
        Simulate gateway disbursement.

        Called by admin (or automated job). Updates status to PROCESSING,
        calls gateway, then PAID or FAILED.
        """
        if payout.status != PayoutStatus.REQUESTED:
            raise ValueError("Only REQUESTED payouts can be processed")

        payout.status = PayoutStatus.PROCESSING
        payout.save(update_fields=["status"])

        # Call gateway
        gateway_result = GatewayAdapter.disburse(
            amount=payout.amount,
            method_code=payout.method.method_code,
            reference=str(payout.id)
        )

        if not gateway_result["success"]:
            payout.status = PayoutStatus.FAILED
            payout.gateway_ref = gateway_result["gateway_ref"]
            payout.save(update_fields=["status", "gateway_ref"])
            logger.warning(f"Payout {payout.id} failed: {gateway_result['error']}")
            return payout

        # Success
        payout.status = PayoutStatus.PAID
        payout.gateway_ref = gateway_result["gateway_ref"]
        payout.paid_at = timezone.now()
        payout.save(update_fields=["status", "gateway_ref", "paid_at"])

        logger.info(f"Payout {payout.id} completed for driver {payout.driver.user_id}")
        return payout

    @staticmethod
    def get_available_earnings(driver: Driver) -> Decimal:
        """
        Calculate driver's available earnings for payout.

        Sum of completed ride fares where driver was assigned, minus already paid out
        and requested/processing amounts (committed payouts).
        In a full implementation, this would use a commission rate from PLATFORM_CONFIG.
        """
        # For MVP: sum of completed ride fares where driver was the driver
        # minus sum of committed payouts (REQUESTED, PROCESSING, PAID)
        from apps.rides.models import Ride, RideStatus

        completed_rides = Ride.objects.filter(
            driver=driver,
            status=RideStatus.COMPLETED
        )
        total_fare = completed_rides.aggregate(
            total=models.Sum("fare_amount")
        )["total"] or Decimal("0.00")

        # Subtract all committed payouts (requested, processing, paid)
        committed_statuses = [PayoutStatus.REQUESTED, PayoutStatus.PROCESSING, PayoutStatus.PAID]
        committed = DriverPayout.objects.filter(
            driver=driver,
            status__in=committed_statuses
        ).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")

        # Apply platform commission (10% from PLATFORM_CONFIG)
        # For MVP, assume 10% commission
        commission_rate = Decimal("0.10")
        net_earnings = total_fare * (Decimal("1.00") - commission_rate)

        available = net_earnings - committed
        return max(available, Decimal("0.00"))

    @staticmethod
    def get_payout_history(driver: Driver) -> models.QuerySet:
        """Get driver's payout history."""
        return DriverPayout.objects.filter(driver=driver)