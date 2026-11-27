"""
Views for SOS Bantay feature.
"""
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, NotFound

from apps.safety.models import SOSAlert, TrustedContact
from apps.safety.serializers import (
    SOSAlertSerializer,
    RaiseSOSAlertSerializer,
    TrustedContactSerializer,
    ResolveSOSAlertSerializer,
)
from apps.safety.services import SOSService
from apps.rides.models import Ride
from apps.accounts.models import Passenger


class IsParticipantOfRide(permissions.BasePermission):
    """Permission: user must be driver or passenger of the ride."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        ride = obj.ride if isinstance(obj, SOSAlert) else obj

        if hasattr(user, "passenger_profile") and ride.passenger_id == user.passenger_profile.user_id:
            return True
        if hasattr(user, "driver_profile") and ride.driver_id == user.driver_profile.user_id:
            return True
        return False


class SOSAlertViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for SOS alerts.

    - POST /api/safety/sos/ — Raise alert (create)
    - GET /api/safety/sos/{id}/ — Get alert details
    - POST /api/safety/sos/{id}/resolve/ — Resolve alert
    - GET /api/safety/sos/ride/{ride_id}/ — Get active alert for ride
    """
    serializer_class = SOSAlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = SOSAlert.objects.select_related("ride", "raised_by").prefetch_related("notifications__contact")

    def get_queryset(self):
        user = self.request.user
        # Users can only see alerts for rides they participate in
        if hasattr(user, "passenger_profile"):
            return self.queryset.filter(ride__passenger__user_id=user.passenger_profile.user_id)
        elif hasattr(user, "driver_profile"):
            return self.queryset.filter(ride__driver__user_id=user.driver_profile.user_id)
        return self.queryset.none()

    def create(self, request, *args, **kwargs):
        """Raise an SOS alert."""
        serializer = RaiseSOSAlertSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        ride = serializer.context["ride"]
        alert = SOSService.raise_alert(
            raised_by=request.user,
            ride=ride,
            alert_type=serializer.validated_data["alert_type"],
            lat=serializer.validated_data["latitude"],
            lng=serializer.validated_data["longitude"],
        )

        output_serializer = SOSAlertSerializer(alert, context={"request": request})
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def resolve(self, request, pk=None):
        """Resolve an SOS alert."""
        # Check if user is participant of the ride before getting object
        try:
            alert = SOSAlert.objects.select_related("ride", "ride__driver", "ride__passenger").get(pk=pk)
        except SOSAlert.DoesNotExist:
            raise NotFound("SOS alert not found")

        # Check if user is participant of the ride
        ride = alert.ride
        user = request.user
        is_participant = False
        if hasattr(user, "passenger_profile") and ride.passenger_id == user.passenger_profile.user_id:
            is_participant = True
        if hasattr(user, "driver_profile") and ride.driver_id == user.driver_profile.user_id:
            is_participant = True

        if not is_participant:
            raise PermissionDenied("You are not a participant of this ride")

        serializer = ResolveSOSAlertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            alert = SOSService.resolve_alert(alert, request.user)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except PermissionError as e:
            raise PermissionDenied(str(e))

        output_serializer = SOSAlertSerializer(alert, context={"request": request})
        return Response(output_serializer.data)

    @action(detail=False, methods=["get"], url_path="ride/(?P<ride_id>[^/.]+)")
    def by_ride(self, request, ride_id=None):
        """Get active SOS alert for a ride."""
        try:
            ride = Ride.objects.get(id=ride_id)
        except Ride.DoesNotExist:
            raise NotFound("Ride not found")

        # Check permission
        user = request.user
        is_participant = False
        if hasattr(user, "passenger_profile") and ride.passenger_id == user.passenger_profile.user_id:
            is_participant = True
        if hasattr(user, "driver_profile") and ride.driver_id == user.driver_profile.user_id:
            is_participant = True

        if not is_participant:
            raise PermissionDenied("You are not a participant of this ride")

        alert = SOSService.get_active_alert_for_ride(ride)
        if alert is None:
            return Response({"detail": "No active SOS alert for this ride"}, status=status.HTTP_404_NOT_FOUND)

        serializer = SOSAlertSerializer(alert, context={"request": request})
        return Response(serializer.data)


class TrustedContactViewSet(viewsets.ModelViewSet):
    """
    ViewSet for trusted contacts (passenger-scoped).

    - GET /api/safety/trusted-contacts/ — List my contacts
    - POST /api/safety/trusted-contacts/ — Add contact
    - GET /api/safety/trusted-contacts/{id}/ — Get contact
    - PATCH /api/safety/trusted-contacts/{id}/ — Update contact
    - DELETE /api/safety/trusted-contacts/{id}/ — Delete contact
    """
    serializer_class = TrustedContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "passenger_profile"):
            return TrustedContact.objects.filter(passenger__user_id=user.passenger_profile.user_id)
        return TrustedContact.objects.none()

    def perform_create(self, serializer):
        # Associate with current user's passenger profile
        passenger = self.request.user.passenger_profile
        serializer.save(passenger=passenger)