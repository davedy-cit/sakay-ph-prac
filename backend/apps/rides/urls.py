from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.rides.views import (
    LocationViewSet, RideModeViewSet, LGUUnitViewSet, RideViewSet, PakyawanGroupViewSet,
    SurgePeriodViewSet, active_surge,
)


router = DefaultRouter()
router.register(r"locations", LocationViewSet, basename="location")
router.register(r"modes", RideModeViewSet, basename="mode")
router.register(r"lgus", LGUUnitViewSet, basename="lgu")
router.register(r"rides", RideViewSet, basename="ride")
router.register(r"pakyawan-groups", PakyawanGroupViewSet, basename="pakyawan-group")
router.register(r"surge", SurgePeriodViewSet, basename="surge-period")

urlpatterns = [
    path("surge/active/", active_surge, name="active-surge"),
    path("", include(router.urls)),
]