"""
URL routes for safety app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.safety.views import SOSAlertViewSet, TrustedContactViewSet

router = DefaultRouter()
router.register(r"sos", SOSAlertViewSet, basename="sos-alert")
router.register(r"trusted-contacts", TrustedContactViewSet, basename="trusted-contact")

urlpatterns = [
    path("", include(router.urls)),
]