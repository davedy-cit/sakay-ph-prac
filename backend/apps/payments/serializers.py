"""
Serializers for payments, wallet and receipts.
"""
from decimal import Decimal
from rest_framework import serializers
from apps.payments.models import (
    PaymentMethodLookup, Wallet, Payment, Receipt, FareShare, WalletTxn, DriverPayout
)
from apps.rides.models import Ride, RideStatus
from apps.accounts.models import Passenger
from apps.core.enums import PaymentMethod, PayoutStatus


class PaymentMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMethodLookup
        fields = ["method_code", "method_name", "is_digital", "gateway_name"]


class WalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ["id", "passenger", "balance", "currency", "updated_at"]
        read_only_fields = ["id", "passenger", "balance", "currency", "updated_at"]


class WalletTopUpSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("1.00"))
    payment_method_code = serializers.CharField(max_length=12)  # GCASH, MAYA


class WalletTxnSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTxn
        fields = ["id", "txn_type", "amount", "balance_after", "gateway_ref", "created_at"]
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    method_name = serializers.CharField(source="method.method_name", read_only=True)
    payer_name = serializers.CharField(source="payer.user.full_name", read_only=True)
    ride_id = serializers.UUIDField(source="ride.id", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "ride_id", "payer", "payer_name", "method", "method_name",
            "wallet", "amount", "gateway_ref", "status", "paid_at",
        ]
        read_only_fields = [
            "id", "ride_id", "payer", "payer_name", "method_name",
            "gateway_ref", "status", "paid_at",
        ]


class ProcessPaymentSerializer(serializers.Serializer):
    """Input for processing a payment for a completed ride."""
    ride_id = serializers.UUIDField()
    method_code = serializers.CharField(max_length=12)

    def validate_ride_id(self, value):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required")

        try:
            ride = Ride.objects.select_related("passenger__user", "payment").get(id=value)
        except Ride.DoesNotExist:
            raise serializers.ValidationError("Ride not found")

        # Only the passenger can pay for their ride
        if not hasattr(request.user, "passenger_profile") or ride.passenger_id != request.user.passenger_profile.user_id:
            raise serializers.ValidationError("You can only pay for your own rides")

        # Ride must be completed
        if ride.status != RideStatus.COMPLETED:
            raise serializers.ValidationError("Ride must be completed before payment")

        # Payment must not already exist
        if hasattr(ride, "payment"):
            raise serializers.ValidationError("Payment already exists for this ride")

        self.context["ride"] = ride
        return value

    def validate_method_code(self, value):
        if not PaymentMethodLookup.objects.filter(method_code=value).exists():
            raise serializers.ValidationError("Invalid payment method")
        return value


class ReceiptSerializer(serializers.ModelSerializer):
    payment_id = serializers.UUIDField(source="payment.id", read_only=True)
    ride_id = serializers.UUIDField(source="payment.ride.id", read_only=True)

    class Meta:
        model = Receipt
        fields = [
            "receipt_no", "payment_id", "ride_id", "total_amount",
            "issued_at", "receipt_url",
        ]
        read_only_fields = fields


class FareShareSerializer(serializers.ModelSerializer):
    passenger_name = serializers.CharField(source="passenger.user.full_name", read_only=True)
    group_id = serializers.UUIDField(source="group.id", read_only=True)

    class Meta:
        model = FareShare
        fields = [
            "id", "payment", "group_id", "passenger", "passenger_name",
            "passenger_count", "share_amount", "is_paid",
        ]
        read_only_fields = fields


class DriverPayoutSerializer(serializers.ModelSerializer):
    method_name = serializers.CharField(source="method.method_name", read_only=True)
    driver_name = serializers.CharField(source="driver.user.full_name", read_only=True)

    class Meta:
        model = DriverPayout
        fields = [
            "id", "driver", "driver_name", "method", "method_name",
            "amount", "gateway_ref", "status", "requested_at", "paid_at",
        ]
        read_only_fields = fields


class RequestPayoutSerializer(serializers.Serializer):
    """Input for requesting a payout."""
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("1.00"))
    method_code = serializers.CharField(max_length=12)

    def validate_method_code(self, value):
        if not PaymentMethodLookup.objects.filter(method_code=value).exists():
            raise serializers.ValidationError("Invalid payment method")
        return value