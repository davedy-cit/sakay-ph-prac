"""
Views for payments, wallet and receipts.
"""
from rest_framework import viewsets, status, permissions
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, PermissionDenied
from django.utils import timezone

from apps.payments.models import (
    PaymentMethodLookup, Wallet, Payment, Receipt, FareShare, WalletTxn, DriverPayout
)
from apps.payments.serializers import (
    PaymentMethodSerializer,
    WalletSerializer, WalletTopUpSerializer, WalletTxnSerializer,
    PaymentSerializer, ProcessPaymentSerializer,
    ReceiptSerializer, FareShareSerializer,
    DriverPayoutSerializer, RequestPayoutSerializer,
)
from apps.payments.services import WalletService, PaymentService, ReceiptService, PayoutService, GatewayAdapter
from apps.rides.models import Ride, RideStatus
from apps.accounts.models import Passenger, Driver
from apps.core.enums import PayoutStatus


class IsPassenger(permissions.BasePermission):
    """Permission: user must have a passenger profile."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and hasattr(request.user, "passenger_profile")


class IsDriver(permissions.BasePermission):
    """Permission: user must have a driver profile."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and hasattr(request.user, "driver_profile")


class PaymentMethodViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only ViewSet for payment methods (lookup data).
    """
    queryset = PaymentMethodLookup.objects.all()
    serializer_class = PaymentMethodSerializer
    permission_classes = [permissions.IsAuthenticated]


class WalletViewSet(viewsets.GenericViewSet):
    """
    ViewSet for wallet operations.

    - GET /api/payments/wallet/ — Get current user's wallet
    - POST /api/payments/wallet/topup/ — Top up wallet
    - GET /api/payments/wallet/transactions/ — List transactions
    """
    permission_classes = [IsPassenger]
    serializer_class = WalletSerializer

    def get_queryset(self):
        return Wallet.objects.filter(passenger__user_id=self.request.user.passenger_profile.user_id)

    def retrieve(self, request, *args, **kwargs):
        """GET /api/payments/wallet/ — returns the wallet for current user."""
        wallet = Wallet.objects.filter(passenger__user_id=request.user.passenger_profile.user_id).first()
        if not wallet:
            # Create wallet if it doesn't exist
            from apps.accounts.models import Passenger
            passenger = Passenger.objects.get(user_id=request.user.passenger_profile.user_id)
            wallet = WalletService.get_or_create_wallet(passenger)
        serializer = self.get_serializer(wallet)
        return Response(serializer.data)

    @action(detail=False, methods=["post"])
    def topup(self, request):
        """POST /api/payments/wallet/topup/ — Top up wallet."""
        serializer = WalletTopUpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        passenger = request.user.passenger_profile
        txn = WalletService.top_up(
            passenger=passenger,
            amount=serializer.validated_data["amount"],
            method_code=serializer.validated_data["payment_method_code"],
        )

        wallet = Wallet.objects.get(passenger=passenger)
        return Response({
            "wallet": WalletSerializer(wallet).data,
            "transaction": WalletTxnSerializer(txn).data,
        }, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def transactions(self, request):
        """GET /api/payments/wallet/transactions/ — List wallet transactions."""
        passenger = request.user.passenger_profile
        txns = WalletService.get_transactions(passenger)
        serializer = WalletTxnSerializer(txns, many=True)
        return Response(serializer.data)


class PaymentViewSet(viewsets.GenericViewSet):
    """
    ViewSet for payment operations.

    - POST /api/payments/payments/ — Process payment for a ride
    - GET /api/payments/payments/{id}/ — Get payment details
    - GET /api/payments/payments/ride/{ride_id}/ — Get payment for a ride
    """
    permission_classes = [IsPassenger]
    serializer_class = PaymentSerializer
    queryset = Payment.objects.select_related("ride", "payer__user", "method", "wallet")

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "passenger_profile"):
            return self.queryset.filter(payer__user_id=user.passenger_profile.user_id)
        return self.queryset.none()

    def create(self, request, *args, **kwargs):
        """POST /api/payments/payments/ — Process payment."""
        serializer = ProcessPaymentSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        ride = serializer.context["ride"]
        passenger = request.user.passenger_profile
        method_code = serializer.validated_data["method_code"]

        payment = PaymentService.process_payment(ride, method_code, passenger)

        output_serializer = PaymentSerializer(payment, context={"request": request})
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        """GET /api/payments/payments/{id}/"""
        return super().retrieve(request, *args, **kwargs)

    @action(detail=False, methods=["get"], url_path="ride/(?P<ride_id>[^/.]+)")
    def by_ride(self, request, ride_id=None):
        """GET /api/payments/payments/ride/{ride_id}/"""
        try:
            ride = Ride.objects.get(id=ride_id)
        except Ride.DoesNotExist:
            raise NotFound("Ride not found")

        # Check permission
        if ride.passenger_id != request.user.passenger_profile.user_id:
            raise PermissionDenied("Not your ride")

        payment = PaymentService.get_payment_for_ride(ride)
        if not payment:
            return Response({"detail": "No payment for this ride"}, status=status.HTTP_404_NOT_FOUND)

        serializer = PaymentSerializer(payment, context={"request": request})
        return Response(serializer.data)


class ReceiptViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for receipts.

    - GET /api/payments/receipts/{receipt_no}/ — Get receipt by receipt number
    - GET /api/payments/receipts/payment/{payment_id}/ — Get receipt for a payment
    """
    serializer_class = ReceiptSerializer
    permission_classes = [IsPassenger]
    lookup_field = "receipt_no"
    queryset = Receipt.objects.select_related("payment__ride", "payment__payer__user")

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "passenger_profile"):
            return self.queryset.filter(payment__payer__user_id=user.passenger_profile.user_id)
        return self.queryset.none()

    @action(detail=False, methods=["get"], url_path="payment/(?P<payment_id>[^/.]+)")
    def by_payment(self, request, payment_id=None):
        """GET /api/payments/receipts/payment/{payment_id}/"""
        try:
            payment = Payment.objects.get(id=payment_id)
        except Payment.DoesNotExist:
            raise NotFound("Payment not found")

        if payment.payer_id != request.user.passenger_profile.user_id:
            raise PermissionDenied("Not your payment")

        try:
            receipt = payment.receipt
        except Receipt.DoesNotExist:
            return Response({"detail": "No receipt for this payment"}, status=status.HTTP_404_NOT_FOUND)

        serializer = ReceiptSerializer(receipt, context={"request": request})
        return Response(serializer.data)


class FareShareViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for fare shares (Pakyawan).

    - GET /api/payments/fare-shares/payment/{payment_id}/ — List shares for a payment
    - GET /api/payments/fare-shares/my/ — List current user's fare shares
    """
    serializer_class = FareShareSerializer
    permission_classes = [IsPassenger]
    queryset = FareShare.objects.select_related("payment", "passenger__user", "group")

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "passenger_profile"):
            return self.queryset.filter(passenger__user_id=user.passenger_profile.user_id)
        return self.queryset.none()

    @action(detail=False, methods=["get"], url_path="payment/(?P<payment_id>[^/.]+)")
    def by_payment(self, request, payment_id=None):
        """GET /api/payments/fare-shares/payment/{payment_id}/"""
        try:
            payment = Payment.objects.get(id=payment_id)
        except Payment.DoesNotExist:
            raise NotFound("Payment not found")

        if payment.payer_id != request.user.passenger_profile.user_id:
            raise PermissionDenied("Not your payment")

        shares = FareShare.objects.filter(payment=payment)
        serializer = FareShareSerializer(shares, many=True, context={"request": request})
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="my")
    def my_shares(self, request):
        """GET /api/payments/fare-shares/my/ — Current user's fare shares"""
        return self.list(request)


class DriverPayoutViewSet(ListModelMixin, RetrieveModelMixin, viewsets.GenericViewSet):
    """
    ViewSet for driver payout operations.

    Driver endpoints:
    - POST /api/payments/payouts/request/ — Request payout
    - GET /api/payments/payouts/my/ — List my payouts
    - GET /api/payments/payouts/{id}/ — Get payout details

    Admin endpoints:
    - GET /api/payments/payouts/ — List all payouts
    - PATCH /api/payments/payouts/{id}/process/ — Process payout
    - PATCH /api/payments/payouts/{id}/complete/ — Mark as paid
    - PATCH /api/payments/payouts/{id}/fail/ — Mark as failed
    """
    serializer_class = DriverPayoutSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = DriverPayout.objects.select_related("driver__user", "method")
    pagination_class = None  # Disable pagination for simple list endpoints

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "driver_profile"):
            return self.queryset.filter(driver__user_id=user.driver_profile.user_id)
        if user.is_staff:
            return self.queryset
        return self.queryset.none()

    @action(detail=False, methods=["post"])
    def request(self, request):
        """POST /api/payments/payouts/request/ — Request payout."""
        if not hasattr(request.user, "driver_profile"):
            raise PermissionDenied("Only drivers can request payouts")

        serializer = RequestPayoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        driver = request.user.driver_profile
        try:
            payout = PayoutService.request_payout(
                driver=driver,
                amount=serializer.validated_data["amount"],
                method_code=serializer.validated_data["method_code"],
            )
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        output_serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def my(self, request):
        """GET /api/payments/payouts/my/ — List current driver's payouts."""
        return self.list(request)

    @action(detail=True, methods=["patch"])
    def process(self, request, pk=None):
        """PATCH /api/payments/payouts/{id}/process/ — Admin: process payout."""
        if not request.user.is_staff:
            raise PermissionDenied("Admin only")

        payout = self.get_object()
        payout = PayoutService.process_payout(payout)

        serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(serializer.data)

    @action(detail=True, methods=["patch"])
    def complete(self, request, pk=None):
        """PATCH /api/payments/payouts/{id}/complete/ — Admin: mark as paid."""
        if not request.user.is_staff:
            raise PermissionDenied("Admin only")

        payout = self.get_object()
        if payout.status != PayoutStatus.PROCESSING:
            return Response(
                {"detail": "Only PROCESSING payouts can be completed"},
                status=status.HTTP_400_BAD_REQUEST
            )

        payout.status = PayoutStatus.PAID
        payout.paid_at = timezone.now()
        payout.save(update_fields=["status", "paid_at"])

        serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(serializer.data)

    @action(detail=True, methods=["patch"])
    def fail(self, request, pk=None):
        """PATCH /api/payments/payouts/{id}/fail/ — Admin: mark as failed."""
        if not request.user.is_staff:
            raise PermissionDenied("Admin only")

        payout = self.get_object()
        payout.status = PayoutStatus.FAILED
        payout.save(update_fields=["status"])

        serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(serializer.data)