from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.rides.views import (
    LocationViewSet, RideModeViewSet, LGUUnitViewSet, RideViewSet, PakyawanGroupViewSet,
)


router = DefaultRouter()
router.register(r"locations", LocationViewSet, basename="location")
router.register(r"modes", RideModeViewSet, basename="mode")
router.register(r"lgus", LGUUnitViewSet, basename="lgu")
router.register(r"rides", RideViewSet, basename="ride")
router.register(r"pakyawan-groups", PakyawanGroupViewSet, basename="pakyawan-group")

urlpatterns = [
    path("", include(router.urls)),
]