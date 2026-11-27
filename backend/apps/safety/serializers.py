"""
Serializers for SOS Bantay feature.
"""
from rest_framework import serializers
from apps.safety.models import SOSAlert, TrustedContact, SOSNotification
from apps.rides.models import Ride
from apps.accounts.models import Passenger


class SOSNotificationSerializer(serializers.ModelSerializer):
    """Nested serializer for notifications within an alert."""
    contact_name = serializers.CharField(source="contact.contact_name", read_only=True)
    contact_mobile = serializers.CharField(source="contact.contact_mobile", read_only=True)
    relationship = serializers.CharField(source="contact.relationship", read_only=True)

    class Meta:
        model = SOSNotification
        fields = [
            "id", "contact_name", "contact_mobile", "relationship",
            "notified_at", "delivery_status",
        ]
        read_only_fields = fields


class SOSAlertSerializer(serializers.ModelSerializer):
    """Serializer for SOS alert with nested notifications."""
    raised_by_name = serializers.CharField(source="raised_by.full_name", read_only=True)
    raised_by_role = serializers.CharField(source="raised_by.user_role", read_only=True)
    ride_id = serializers.UUIDField(source="ride.id", read_only=True)
    raised_by = serializers.UUIDField(source="raised_by.id", read_only=True)
    notifications = SOSNotificationSerializer(many=True, read_only=True)
    coordinates = serializers.SerializerMethodField()
    is_open = serializers.BooleanField(read_only=True)
    notified_count = serializers.IntegerField(read_only=True)
    response_seconds = serializers.IntegerField(read_only=True)

    class Meta:
        model = SOSAlert
        fields = [
            "id", "ride_id", "raised_by", "raised_by_name", "raised_by_role",
            "alert_type", "alert_lat", "alert_long", "coordinates",
            "status", "triggered_at", "resolved_at",
            "is_open", "notified_count", "notifications", "response_seconds",
        ]
        read_only_fields = [
            "id", "ride_id", "raised_by", "raised_by_name", "raised_by_role",
            "triggered_at", "resolved_at", "is_open", "notified_count", "notifications", "response_seconds",
        ]

    def get_coordinates(self, obj):
        return obj.coordinates


class RaiseSOSAlertSerializer(serializers.Serializer):
    """Input serializer for raising an SOS alert."""
    ride_id = serializers.UUIDField()
    alert_type = serializers.CharField(max_length=20)  # e.g., "accident", "harassment", "breakdown"
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)

    def validate_ride_id(self, value):
        """Ensure ride exists and user is a participant."""
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required")

        try:
            ride = Ride.objects.select_related("driver__user", "passenger__user").get(id=value)
        except Ride.DoesNotExist:
            raise serializers.ValidationError("Ride not found")

        # User must be driver or passenger of this ride
        user = request.user
        is_participant = False
        if hasattr(user, "passenger_profile") and ride.passenger_id == user.passenger_profile.user_id:
            is_participant = True
        if hasattr(user, "driver_profile") and ride.driver_id == user.driver_profile.user_id:
            is_participant = True

        if not is_participant:
            raise serializers.ValidationError("You are not a participant of this ride")

        # Check if SOS already exists for this ride
        if hasattr(ride, "sos_alert"):
            raise serializers.ValidationError("SOS alert already exists for this ride")

        self.context["ride"] = ride
        return value

    def validate(self, attrs):
        """Validate coordinates are in valid range."""
        lat = attrs["latitude"]
        lng = attrs["longitude"]
        if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            raise serializers.ValidationError("Invalid coordinates: lat must be [-90,90], lng must be [-180,180]")
        return attrs


class TrustedContactSerializer(serializers.ModelSerializer):
    """Serializer for trusted contacts."""
    # passenger is set automatically by the view based on request.user
    # Not included in input fields - set by perform_create in view

    class Meta:
        model = TrustedContact
        fields = ["id", "contact_name", "contact_mobile", "relationship"]
        read_only_fields = ["id"]
        extra_kwargs = {
            "contact_mobile": {"max_length": 15},
        }

    def validate(self, attrs):
        # Ensure the user is a passenger
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            user_passenger = getattr(request.user, "passenger_profile", None)
            if user_passenger is None:
                raise serializers.ValidationError("Only passengers can manage trusted contacts")

            # Check for duplicate contact_mobile for this passenger (on create)
            contact_mobile = attrs.get("contact_mobile")
            if contact_mobile and self.instance is None:  # Only on create
                if TrustedContact.objects.filter(passenger=user_passenger, contact_mobile=contact_mobile).exists():
                    raise serializers.ValidationError({"contact_mobile": "This contact mobile number already exists for you."})
        return attrs


class ResolveSOSAlertSerializer(serializers.Serializer):
    """Empty serializer for resolve action (just needs authentication)."""
    pass