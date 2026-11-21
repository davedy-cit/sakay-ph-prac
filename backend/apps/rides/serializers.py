"""Ride-domain API serializers.

`Location` is the booking screens' write path; the lookups are read-only
because their rows are reference data owned by seed_lookups and the admin.
"""

from decimal import Decimal
from rest_framework import serializers
from django.core.validators import MinValueValidator, MaxValueValidator

from apps.accounts.models import LGUUnit
from apps.rides.models import Ride, RideLeg, RideModeLookup, Location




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