"""Ride-domain endpoints — thin CRUD over the Phase 2 models."""

from decimal import Decimal

from django.db.models import ProtectedError
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes
from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.models import LGUUnit, Passenger, Driver
from apps.rides.models import Location, RideModeLookup, Ride, RideStatus, SurgePeriod
from apps.rides.serializers import (
    LGUUnitSerializer, LocationSerializer, RideModeSerializer, RideSerializer, RideRequestSerializer, RidePreviewSerializer,
        CancelRideSerializer, MatchStateSerializer, CompleteRideSerializer,
        PakyawanGroupSerializer, GroupCreateSerializer, GroupJoinSerializer, FareShareSerializer,
        SurgePeriodSerializer, CreateSurgePeriodSerializer, ActiveSurgeSerializer,
)


from apps.rides.services import RideService, CancelActor, CancelReason, SurgeService
from apps.accounts.permissions import IsPassenger, IsDriver
from apps.rides.models import PakyawanGroup, GroupStatus

from apps.rides.serializers import RideChainRequestSerializer
from apps.payments.models import Payment, PaymentMethodLookup, PaymentStatus



class ProtectedDestroyMixin:
    """Turns the models' PROTECT foreign keys into a clean 409.

    LOCATION is referenced by RIDE with on_delete=PROTECT. Without this
    mixin, deleting a referenced location surfaces Django's raw 500; with
    it, the client learns the row is load-bearing.
    """

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This row is referenced by other records and cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )


class LocationViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Location.objects.all()
    serializer_class = LocationSerializer


class RideModeViewSet(viewsets.ReadOnlyModelViewSet):
    """The rate card. Lookup by mode_code — /api/modes/TRICYCLE/."""

    queryset = RideModeLookup.objects.all()
    serializer_class = RideModeSerializer
    lookup_field = "mode_code"


class LGUUnitViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = LGUUnit.objects.all()
    serializer_class = LGUUnitSerializer
    lookup_field = "lgu_code"


class RideViewSet(viewsets.ModelViewSet):
    """
    Ride lifecycle endpoints.

    POST   /api/rides/               → request_ride (preview + dispatch)
    GET    /api/rides/               → list passenger's rides
    GET    /api/rides/{id}/          → ride detail with legs
    POST   /api/rides/{id}/cancel/   → cancel_ride
    GET    /api/rides/{id}/match-state/ → poll matching status
    POST   /api/rides/{id}/accept/   → driver accepts match (driver only)
    POST   /api/rides/{id}/start/    → driver starts trip (driver only)
    POST   /api/rides/{id}/arrive/   → driver arrives at pickup (driver only)
    POST   /api/rides/{id}/complete/ → driver completes ride (driver only)
    """

    queryset = Ride.objects.select_related(
        "passenger__user", "driver__user", "driver__vehicle",
        "pickup", "dropoff", "legs__mode"
    ).prefetch_related("legs")

    def get_serializer_class(self):
        if self.action == "create":
            return RideRequestSerializer
        if self.action == "chain":
            return RideChainRequestSerializer
        if self.action == "preview":
            return RidePreviewSerializer
        if self.action == "cancel":
            return CancelRideSerializer
        if self.action == "match_state":
            return MatchStateSerializer
        if self.action == "complete":
            return CompleteRideSerializer
        return RideSerializer

    def get_permissions(self):
        if self.action in ["accept", "start", "arrive", "complete"]:
            return [IsDriver()]
        return [IsPassenger()]  # passengers can only see their own rides

    def get_queryset(self):
        user = self.request.user
        if user.user_role == "PASSENGER":
            return self.queryset.filter(passenger__user=user)
        elif user.user_role == "DRIVER":
            return self.queryset.filter(driver__user=user)
        return self.queryset.none()

    @extend_schema(
        request=RideRequestSerializer,
        responses={201: RideSerializer},
    )
    def create(self, request, *args, **kwargs):
        """Request a new ride: preview fare + dispatch to drivers."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        passenger = Passenger.objects.get(user=request.user)
        mode = RideModeLookup.objects.get(mode_code=data["mode_code"])

        # Look up active surge for pickup location
        surge_multiplier = SurgeService.get_active_surge_multiplier(
            data["pickup_lat"], data["pickup_lng"], mode.mode_code
        )

        service = RideService()
        ride = service.request_ride(
            passenger=passenger,
            pickup_lat=data["pickup_lat"],
            pickup_lng=data["pickup_lng"],
            dropoff_lat=data["dropoff_lat"],
            dropoff_lng=data["dropoff_lng"],
            mode=mode,
            is_pakyawan=data.get("is_pakyawan", False),
            surge_multiplier=surge_multiplier,
            payment_method_code=data.get("payment_method_code", "CASH"),
        )

        return Response(RideSerializer(ride).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[
            OpenApiParameter("pickup_lat", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("pickup_lng", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("dropoff_lat", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("dropoff_lng", type={"type": "string", "format": "decimal"}),
            OpenApiParameter("mode_code", type={"type": "string"}),
            OpenApiParameter("is_pakyawan", type={"type": "boolean"}),
        ],
        responses={200: RidePreviewSerializer},
    )
    @action(detail=False, methods=["get"], url_path="preview")
    def preview(self, request):
        """Fare preview without creating a ride."""
        # Validate query params via serializer (reuse create serializer logic)
        pickup_lat = Decimal(request.query_params["pickup_lat"])
        pickup_lng = Decimal(request.query_params["pickup_lng"])
        dropoff_lat = Decimal(request.query_params["dropoff_lat"])
        dropoff_lng = Decimal(request.query_params["dropoff_lng"])
        mode_code = request.query_params["mode_code"]
        is_pakyawan = request.query_params.get("is_pakyawan", "false").lower() == "true"

        mode = RideModeLookup.objects.get(mode_code=mode_code)

        # Look up active surge for pickup location
        surge_multiplier = SurgeService.get_active_surge_multiplier(
            pickup_lat, pickup_lng, mode.mode_code
        )

        service = RideService()
        preview = service.preview_fare(
            pickup_lat, pickup_lng, dropoff_lat, dropoff_lng,
            mode, is_pakyawan, surge_multiplier,
        )

        return Response(RidePreviewSerializer(preview).data)

    @extend_schema(
        request=CancelRideSerializer,
        responses={200: RideSerializer},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel a ride (passenger or driver)."""
        ride = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = CancelReason(serializer.validated_data["reason"])

        # Determine actor from current user
        if request.user.user_role == "PASSENGER":
            actor = CancelActor.PASSENGER
        elif request.user.user_role == "DRIVER":
            actor = CancelActor.DRIVER
        else:
            actor = CancelActor.SYSTEM

        service = RideService()
        result = service.cancel_ride(ride, actor, reason)

        # Return updated ride + cancellation details
        response_data = RideSerializer(ride).data
        response_data["cancellation"] = {
            "fee_charged": str(result.fee_charged),
            "refund_amount": str(result.refund_amount),
            "driver_penalty": result.driver_penalty,
            "message": result.message,
            "cancelled_by": result.cancelled_by.value,
            "reason": result.reason.value,
        }
        return Response(response_data)

    @extend_schema(responses={200: MatchStateSerializer})
    @action(detail=True, methods=["get"], url_path="match-state")
    def match_state(self, request, pk=None):
        """Poll for driver match status."""
        ride = self.get_object()
        if not ride.match_id:
            return Response(
                {"error": "No match in progress"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = RideService()
        match_result = service.get_match_state(ride.match_id)

        if not match_result:
            return Response(
                {"error": "Match expired or not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(MatchStateSerializer({
            "match_id": match_result.match_id,
            "status": match_result.status.value,
            "message": match_result.message,
        }).data)

    # ── Driver actions ──

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="accept")
    def accept(self, request, pk=None):
        """Driver accepts the ride offer."""
        ride = self.get_object()
        driver = Driver.objects.get(user=request.user)

        if ride.status != RideStatus.REQUESTED:
            return Response(
                {"error": f"Cannot accept: ride is {ride.status}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = RideService()
        service.handle_driver_response(
            ride.match_id, driver, accepted=True
        )

        ride.refresh_from_db()
        return Response(RideSerializer(ride).data)

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="decline")
    def decline(self, request, pk=None):
        """Driver declines the ride offer."""
        ride = self.get_object()
        driver = Driver.objects.get(user=request.user)

        service = RideService()
        service.handle_driver_response(
            ride.match_id, driver, accepted=False
        )

        ride.refresh_from_db()
        return Response(RideSerializer(ride).data)

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="start")
    def start(self, request, pk=None):
        """Driver starts trip → EN_ROUTE."""
        ride = self.get_object()
        if ride.driver.user != request.user:
            return Response(
                {"error": "Not your ride"},
                status=status.HTTP_403_FORBIDDEN,
            )

        service = RideService()
        ride = service.start_ride(ride)
        return Response(RideSerializer(ride).data)

    @extend_schema(responses={200: RideSerializer})
    @action(detail=True, methods=["post"], url_path="arrive")
    def arrive(self, request, pk=None):
        """Driver arrives at pickup → ONGOING."""
        ride = self.get_object()
        if ride.driver.user != request.user:
            return Response(
                {"error": "Not your ride"},
                status=status.HTTP_403_FORBIDDEN,
            )

        service = RideService()
        ride = service.arrive_at_pickup(ride)
        return Response(RideSerializer(ride).data)

    @extend_schema(
        request=CompleteRideSerializer,
        responses={200: RideSerializer},
    )
    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        """Driver completes ride → COMPLETED."""
        ride = self.get_object()
        if ride.driver.user != request.user:
            return Response(
                {"error": "Not your ride"},
                status=status.HTTP_403_FORBIDDEN,
            )

        actual_distance = Decimal(request.data["actual_distance_km"])

        service = RideService()
        ride = service.complete_ride(ride, actual_distance)
        return Response(RideSerializer(ride).data)

    @extend_schema(
        request=RideChainRequestSerializer,
        responses={201: RideSerializer},
    )
    @action(detail=False, methods=["post"], url_path="chain")
    def chain(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        passenger = Passenger.objects.get(user=request.user)

        service = RideService()
        ride = service.request_ride_chain(
            passenger=passenger,
            legs_data=data["legs"],
            payment_method_code=data.get("payment_method_code", "CASH"),
        )

        return Response(RideSerializer(ride).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        responses={200: RideSerializer, 404: OpenApiTypes.OBJECT},
    )
    @action(detail=False, methods=["get"], url_path="current")
    def current(self, request):
        """Get the passenger's current active ride (if any)."""
        user = request.user
        if user.user_role != "PASSENGER":
            return Response(
                {"detail": "Only passengers can access current ride."},
                status=status.HTTP_403_FORBIDDEN,
            )
        from apps.rides.models import RideStatus
        active_statuses = [
            RideStatus.REQUESTED,
            RideStatus.MATCHED,
            RideStatus.DRIVER_EN_ROUTE,
            RideStatus.ONGOING,
        ]
        ride = Ride.objects.filter(
            passenger__user=user,
            status__in=active_statuses,
        ).select_related(
            "passenger__user", "driver__user", "driver__vehicle",
            "pickup", "dropoff", "legs__mode"
        ).prefetch_related("legs").first()

        if not ride:
            return Response(
                {"detail": "No active ride found."},
                status=status.HTTP_404_NOT_FOUND
            )

        return Response(RideSerializer(ride).data)


class PakyawanGroupViewSet(viewsets.GenericViewSet):
    """
    Pakyawan (shared ride) group management.

    Endpoints:
    - POST /api/pakyawan-groups/create/     — create group
    - POST /api/pakyawan-groups/{id}/join/  — join group
    - POST /api/pakyawan-groups/{id}/leave/ — leave group
    - POST /api/pakyawan-groups/{id}/dispatch/ — dispatch group (driver accept)
    - POST /api/pakyawan-groups/{id}/split/ — split fare (ride complete)
    - GET  /api/pakyawan-groups/{id}/       — get group details
    """
    queryset = PakyawanGroup.objects.select_related("ride", "ride__passenger", "ride__passenger__user")
    serializer_class = PakyawanGroupSerializer
    permission_classes = [IsPassenger]

    def get_serializer_class(self):
        if self.action == "create":
            return GroupCreateSerializer
        if self.action in ["join", "leave"]:
            return GroupJoinSerializer
        return PakyawanGroupSerializer

    @extend_schema(
        request=GroupCreateSerializer,
        responses={201: PakyawanGroupSerializer},
    )
    @action(detail=False, methods=["post"], url_path="create")
    def create_group(self, request):
        """Create a Pakyawan group for a ride leg."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        ride = Ride.objects.get(ride_id=data["ride_id"])
        # Ensure passenger owns this ride
        if ride.passenger.user != request.user:
            return Response({"detail": "Not your ride."}, status=status.HTTP_403_FORBIDDEN)

        service = RideService()
        group = service.create_group(
            ride=ride,
            leg_no=data["leg_no"],
            direction=data["direction"],
            max_seats=data["max_seats"],
        )

        return Response(PakyawanGroupSerializer(group).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=GroupJoinSerializer,
        responses={200: PakyawanGroupSerializer},
    )
    @action(detail=True, methods=["post"], url_path="join")
    def join(self, request, pk=None):
        """Join a Pakyawan group."""
        group = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        passenger_id = serializer.validated_data["passenger_id"]

        passenger = Passenger.objects.get(passenger_id=passenger_id)
        if passenger.user != request.user:
            return Response({"detail": "Not your passenger profile."}, status=status.HTTP_403_FORBIDDEN)

        service = RideService()
        group = service.join_group(group, passenger)

        return Response(PakyawanGroupSerializer(group).data)

    @extend_schema(responses={200: PakyawanGroupSerializer})
    @action(detail=True, methods=["post"], url_path="leave")
    def leave(self, request, pk=None):
        """Leave a Pakyawan group."""
        group = self.get_object()
        passenger = Passenger.objects.get(user=request.user)

        service = RideService()
        group = service.leave_group(group, passenger)

        return Response(PakyawanGroupSerializer(group).data)

    @extend_schema(responses={200: PakyawanGroupSerializer})
    @action(detail=True, methods=["post"], url_path="dispatch")
    def dispatch(self, request, pk=None):
        """Dispatch group (called when driver accepts ride)."""
        group = self.get_object()

        service = RideService()
        group = service.dispatch_group(group)

        return Response(PakyawanGroupSerializer(group).data)

    @extend_schema(responses={200: FareShareSerializer(many=True)})
    @action(detail=True, methods=["post"], url_path="split")
    def split(self, request, pk=None):
        """Split fare among group members (called when ride completes)."""
        group = self.get_object()

        # Get payment for this ride
        payment = Payment.objects.filter(ride=group.ride).first()
        if not payment:
            return Response({"detail": "No payment found for this ride."}, status=status.HTTP_400_BAD_REQUEST)

        service = RideService()
        shares = service.split_fare(group, payment)

        return Response(FareShareSerializer(shares, many=True).data)


# ──────────────────────────────────────────────────────────────────────
# Bagyo Mode (Surge) ViewSet
# ──────────────────────────────────────────────────────────────────────

class SurgePeriodViewSet(viewsets.ModelViewSet):
    """
    ViewSet for SurgePeriod management (admin/operations).

    - GET /api/rides/surge/ — List surge periods
    - POST /api/rides/surge/ — Create surge period
    - GET /api/rides/surge/{id}/ — Get surge period
    - PATCH /api/rides/surge/{id}/ — Update surge period
    - DELETE /api/rides/surge/{id}/ — Deactivate surge period (soft delete)
    """
    queryset = SurgePeriod.objects.select_related("lgu").all()
    permission_classes = [permissions.IsAuthenticated]  # In production: IsAdminUser

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return CreateSurgePeriodSerializer
        return SurgePeriodSerializer

    def destroy(self, request, *args, **kwargs):
        """Soft delete — set is_active=False."""
        surge = self.get_object()
        surge.is_active = False
        surge.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])  # Public endpoint for fare preview
def active_surge(request):
    """
    Get active surge for a location.

    Query params:
    - lat (required): latitude
    - lng (required): longitude
    - mode_code (optional): ride mode code

    Returns 200 with surge details or 404 if no active surge.
    """
    from decimal import Decimal

    lat = request.query_params.get("lat")
    lng = request.query_params.get("lng")
    mode_code = request.query_params.get("mode_code")

    if not lat or not lng:
        return Response(
            {"error": "lat and lng query parameters are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        lat = Decimal(lat)
        lng = Decimal(lng)
    except Exception:
        return Response(
            {"error": "Invalid lat/lng format"},
            status=status.HTTP_400_BAD_REQUEST
        )

    surge = SurgeService.get_active_surge_for_location(lat, lng, mode_code)

    if surge is None:
        return Response(
            {"detail": "No active surge for this location"},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = ActiveSurgeSerializer(surge)
    return Response(serializer.data)
