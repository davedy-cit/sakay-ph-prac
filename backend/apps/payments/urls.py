"""
URL routes for payments app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.payments.views import (
    PaymentMethodViewSet, WalletViewSet, PaymentViewSet,
    ReceiptViewSet, FareShareViewSet, DriverPayoutViewSet,
)

router = DefaultRouter()
router.register(r"payment-methods", PaymentMethodViewSet, basename="payment-method")
router.register(r"wallet", WalletViewSet, basename="wallet")
router.register(r"payments", PaymentViewSet, basename="payment")
router.register(r"receipts", ReceiptViewSet, basename="receipt")
router.register(r"fare-shares", FareShareViewSet, basename="fare-share")
router.register(r"payouts", DriverPayoutViewSet, basename="payout")

# Custom URL for wallet retrieve without pk
urlpatterns = [
    path("", include(router.urls)),
    path("wallet/", WalletViewSet.as_view({"get": "retrieve"}), name="wallet-detail"),
]