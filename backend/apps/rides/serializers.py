"""Ride-domain API serializers.

`Location` is the booking screens' write path; the lookups are read-only
because their rows are reference data owned by seed_lookups and the admin.
"""

from decimal import Decimal
from rest_framework import serializers
from django.core.validators import MinValueValidator, MaxValueValidator

from apps.accounts.models import LGUUnit
from apps.rides.models import Ride, RideLeg, RideModeLookup, Location, RideStatus, PakyawanGroup, GroupStatus, SurgePeriod
from apps.payments.models import FareShare




class LGUUnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = LGUUnit
        fields = ["lgu_code", "lgu_name", "province", "region", "contact_no"]



class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["id", "street", "barangay", "city", "province", "landmark",
                  "latitude", "longitude"]
        read_only_fields = ["id"]
        extra_kwargs = {
            "latitude": {
                "validators": [
                    MinValueValidator(-90),
                    MaxValueValidator(90),
                ]
            },
            "longitude": {
                "validators": [
                    MinValueValidator(-180),
                    MaxValueValidator(180),
                ]
            },
        }


class RideModeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RideModeLookup
        fields = ["mode_code", "mode_name", "base_fare", "per_km_rate",
                  "seat_capacity", "is_shared", "booking_fee"]


class FareBreakdownSerializer(serializers.Serializer):
    base_fare = serializers.DecimalField(max_digits=10, decimal_places=2)
    distance_fare = serializers.DecimalField(max_digits=10, decimal_places=2)
    booking_fee = serializers.DecimalField(max_digits=10, decimal_places=2)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2)
    surge_multiplier = serializers.DecimalField(max_digits=4, decimal_places=2)
    surge_amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    leg_fare = serializers.DecimalField(max_digits=10, decimal_places=2)
    platform_share = serializers.DecimalField(max_digits=10, decimal_places=2)
    driver_share = serializers.DecimalField(max_digits=10, decimal_places=2)
    passenger_share = serializers.DecimalField(max_digits=10, decimal_places=2)
    is_pakyawan = serializers.BooleanField()
    seat_capacity = serializers.IntegerField()


class RidePreviewSerializer(serializers.Serializer):
    estimated_distance_km = serializers.DecimalField(max_digits=8, decimal_places=2)
    estimated_duration_minutes = serializers.IntegerField()
    fare_breakdown = FareBreakdownSerializer()
    surge_multiplier = serializers.DecimalField(max_digits=4, decimal_places=2)
    is_pakyawan = serializers.BooleanField()


class RideLegSerializer(serializers.ModelSerializer):
    mode = RideModeSerializer(read_only=True)
    origin = LocationSerializer(source="origin_location", read_only=True)
    destination = LocationSerializer(source="dest_location", read_only=True)

    class Meta:
        model = RideLeg
        fields = ["id", "leg_no", "mode", "origin", "destination",
                  "distance_km", "fare", "surge", "status"]
        read_only_fields = fields


class RideSerializer(serializers.ModelSerializer):
    pickup = LocationSerializer(read_only=True)
    dropoff = LocationSerializer(read_only=True)
    legs = RideLegSerializer(many=True, read_only=True)
    driver_name = serializers.CharField(source="driver.user.full_name", read_only=True)
    vehicle_plate = serializers.CharField(source="driver.vehicle.plate_number", read_only=True)

    class Meta:
        model = Ride
        fields = ["id", "passenger", "driver", "driver_name", "vehicle_plate",
                  "pickup", "dropoff", "status", "fare_amount",
                  "surge_multiplier", "is_pakyawan", "payment_method_code",
                  "match_id", "cancellation_reason", "cancellation_fee",
                  "request_time", "matched_at", "ended_at", "legs"]
        read_only_fields = fields


class RideRequestSerializer(serializers.Serializer):
    """Input for POST /api/rides/ — request a new ride."""
    pickup_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    pickup_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    dropoff_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    dropoff_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    mode_code = serializers.CharField(max_length=20)
    is_pakyawan = serializers.BooleanField(default=False)
    payment_method_code = serializers.CharField(max_length=20, default="CASH")


class CancelRideSerializer(serializers.Serializer):
    """Input for POST /api/rides/{id}/cancel/."""
    reason = serializers.ChoiceField(choices=[
        ("PASSENGER_CHANGED_MIND", "Passenger changed mind"),
        ("DRIVER_UNAVAILABLE", "Driver unavailable"),
        ("NO_DRIVER_FOUND", "No driver found"),
        ("DRIVER_TIMEOUT", "Driver timeout"),
        ("SAFETY", "Safety concern"),
        ("OTHER", "Other"),
    ], default="OTHER")


class MatchStateSerializer(serializers.Serializer):
    """Output for GET /api/rides/{id}/match-state/."""
    match_id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=[
        ("PENDING", "Pending"),
        ("ACCEPTED", "Accepted"),
        ("DECLINED", "Declined"),
        ("TIMED_OUT", "Timed out"),
        ("NO_DRIVERS", "No drivers"),
    ])
    message = serializers.CharField(allow_blank=True)


class CompleteRideSerializer(serializers.Serializer):
    """Input for POST /api/rides/{id}/complete/."""
    actual_distance_km = serializers.DecimalField(max_digits=8, decimal_places=2)


class RideLegCreateSerializer(serializers.Serializer):
    """One leg in a trip chain request."""
    leg_no = serializers.IntegerField(min_value=1)
    mode_code = serializers.CharField(max_length=20)
    origin_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    origin_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    dest_lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    dest_lng = serializers.DecimalField(max_digits=9, decimal_places=6)
    surge_multiplier = serializers.DecimalField(max_digits=4, decimal_places=2, default=Decimal("1.00"))
    is_pakyawan = serializers.BooleanField(default=False)


class RideChainRequestSerializer(serializers.Serializer):
    """Input for POST /api/rides/chain/ — request a multi-leg ride."""
    legs = RideLegCreateSerializer(many=True)
    payment_method_code = serializers.CharField(max_length=20, default="CASH")

    def validate_legs(self, value):
        if not value:
            raise serializers.ValidationError("At least one leg is required.")
        # Check sequential leg_no starting at 1
        leg_nos = sorted([leg["leg_no"] for leg in value])
        if leg_nos != list(range(1, len(value) + 1)):
            raise serializers.ValidationError("leg_no must be sequential starting from 1 (1, 2, 3...).")
        # Check each leg has a valid mode
        for leg in value:
            if not RideModeLookup.objects.filter(mode_code=leg["mode_code"]).exists():
                raise serializers.ValidationError(f"Invalid mode_code: {leg['mode_code']}")
        return value


# ──────────────────────────────────────────────────────────────────────
# Pakyawan (shared ride) serializers
# ──────────────────────────────────────────────────────────────────────

class PakyawanGroupSerializer(serializers.ModelSerializer):
    """Read serializer for Pakyawan group."""
    ride = RideSerializer(read_only=True)
    creator = serializers.SerializerMethodField()
    available_seats = serializers.SerializerMethodField()
    group_id = serializers.UUIDField(source="id", read_only=True)

    class Meta:
        model = PakyawanGroup
        fields = [
            "group_id", "ride", "leg_no", "direction", "max_seats",
            "matched_seats", "available_seats", "group_status",
            "creator",
        ]
        read_only_fields = fields

    def get_creator(self, obj):
        from apps.accounts.serializers import PassengerSerializer
        return PassengerSerializer(obj.ride.passenger).data

    def get_available_seats(self, obj):
        return obj.max_seats - obj.matched_seats


class GroupCreateSerializer(serializers.Serializer):
    """Create a Pakyawan group for a ride leg."""
    ride_id = serializers.UUIDField()
    leg_no = serializers.IntegerField(min_value=1)
    direction = serializers.CharField(max_length=120)
    max_seats = serializers.IntegerField(min_value=2, max_value=8)

    def validate_ride_id(self, value):
        try:
            ride = Ride.objects.get(ride_id=value)
        except Ride.DoesNotExist:
            raise serializers.ValidationError("Ride not found.")
        if ride.status not in [RideStatus.REQUESTED, RideStatus.MATCHED]:
            raise serializers.ValidationError("Group can only be created while ride is REQUESTED or MATCHED.")
        if hasattr(ride, "pakyawan_group"):
            raise serializers.ValidationError("Ride already has a Pakyawan group.")
        # Validate leg_no exists
        leg_no = self.initial_data.get("leg_no")
        if leg_no and not ride.legs.filter(leg_no=leg_no).exists():
            raise serializers.ValidationError("Invalid leg_no for this ride.")
        return value


class GroupJoinSerializer(serializers.Serializer):
    """Join an existing Pakyawan group."""
    passenger_id = serializers.UUIDField()

    def validate_passenger_id(self, value):
        from apps.accounts.models import Passenger
        try:
            Passenger.objects.get(passenger_id=value)
        except Passenger.DoesNotExist:
            raise serializers.ValidationError("Passenger not found.")
        return value


class FareShareSerializer(serializers.ModelSerializer):
    """Read serializer for fare share."""
    passenger = serializers.SerializerMethodField()

    class Meta:
        model = FareShare
        fields = [
            "id", "payment", "passenger", "group", "passenger_count",
            "share_amount", "is_paid",
        ]
        read_only_fields = fields

    def get_passenger(self, obj):
        from apps.accounts.serializers import PassengerSerializer
        return PassengerSerializer(obj.passenger).data


# ──────────────────────────────────────────────────────────────────────
# Bagyo Mode (Surge) serializers
# ──────────────────────────────────────────────────────────────────────

class SurgePeriodSerializer(serializers.ModelSerializer):
    """Serializer for SurgePeriod CRUD."""
    lgu_code = serializers.CharField(source="lgu.lgu_code", read_only=True)
    lgu_name = serializers.CharField(source="lgu.lgu_name", read_only=True)

    class Meta:
        model = SurgePeriod
        fields = [
            "id", "lgu_code", "lgu_name", "surge_label", "trigger_type",
            "multiplier", "starts_at", "ends_at", "is_active",
        ]
        read_only_fields = ["id", "lgu_code", "lgu_name"]


class CreateSurgePeriodSerializer(serializers.ModelSerializer):
    """Input serializer for creating a surge period."""
    lgu_code = serializers.CharField(required=False, allow_null=True, write_only=True)

    class Meta:
        model = SurgePeriod
        fields = [
            "lgu_code", "surge_label", "trigger_type",
            "multiplier", "starts_at", "ends_at", "is_active",
        ]

    def validate_multiplier(self, value):
        if value < Decimal("1.00"):
            raise serializers.ValidationError("Multiplier must be >= 1.00")
        return value

    def validate(self, attrs):
        if attrs["starts_at"] >= attrs["ends_at"]:
            raise serializers.ValidationError("starts_at must be before ends_at")
        return attrs

    def create(self, validated_data):
        lgu_code = validated_data.pop("lgu_code", None)
        lgu = None
        if lgu_code:
            from apps.accounts.models import LGUUnit
            try:
                lgu = LGUUnit.objects.get(lgu_code=lgu_code)
            except LGUUnit.DoesNotExist:
                raise serializers.ValidationError({"lgu_code": f"LGU with code {lgu_code} not found"})
        return SurgePeriod.objects.create(lgu=lgu, **validated_data)


class ActiveSurgeSerializer(serializers.Serializer):
    """Response for active surge lookup."""
    surge_id = serializers.UUIDField(source="id")
    surge_label = serializers.CharField()
    trigger_type = serializers.CharField()
    multiplier = serializers.DecimalField(max_digits=4, decimal_places=2)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()