"""
SOS Service — domain logic for SOS Bantay feature.

Encapsulates:
- Raising an alert with position snapshot
- Fan-out to trusted contacts (simulated delivery)
- Resolution lifecycle
"""
import logging
from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from apps.safety.models import SOSAlert, TrustedContact, SOSNotification
from apps.core.enums import SOSStatus, DeliveryStatus
from apps.rides.models import Ride
from apps.accounts.models import User

logger = logging.getLogger(__name__)


class SOSService:
    """Domain service for SOS alert operations."""

    @staticmethod
    def raise_alert(raised_by: User, ride: Ride, alert_type: str, lat: Decimal, lng: Decimal) -> SOSAlert:
        """
        Create SOS alert, snapshot position, fan-out to trusted contacts.

        Args:
            raised_by: User raising the alert (passenger or driver)
            ride: Ride the alert is associated with
            alert_type: Free text, e.g., "accident", "harassment", "breakdown"
            lat: Latitude at moment of alert (snapped from TRIP_TRACKING or GPS)
            lng: Longitude at moment of alert

        Returns:
            Created SOSAlert with notifications fan-out initiated.
        """
        # Create the alert — position is SNAPSHOTTED here, not read from TRIP_TRACKING later
        with transaction.atomic():
            alert = SOSAlert.objects.create(
                ride=ride,
                raised_by=raised_by,
                alert_type=alert_type,
                alert_lat=lat,
                alert_long=lng,
                status=SOSStatus.TRIGGERED,
            )

            # Fan-out to trusted contacts (only passenger's contacts)
            passenger = ride.passenger
            contacts = TrustedContact.objects.filter(passenger=passenger)

            for contact in contacts:
                notification = SOSNotification.objects.create(
                    alert=alert,
                    contact=contact,
                    delivery_status=DeliveryStatus.SENT,
                )
                # Simulate delivery — in real app this would call SMS gateway
                # Here we just mark as DELIVERED immediately for demo
                notification.mark_delivered()

            # Update alert status to NOTIFIED (contacts have been notified)
            if contacts.exists():
                alert.status = SOSStatus.NOTIFIED
                alert.save(update_fields=["status"])

            logger.info(f"SOS alert {alert.id} raised for ride {ride.id} by {raised_by.full_name} ({alert_type})")

            # Broadcast via Channels to ride group (driver + passenger)
            SOSService._broadcast_sos(alert)

            return alert

    @staticmethod
    def _broadcast_sos(alert: SOSAlert) -> None:
        """Broadcast SOS alert to ride WebSocket group."""
        try:
            channel_layer = get_channel_layer()
            group_name = f"ride_{alert.ride_id}"

            async_to_sync(channel_layer.group_send)(group_name, {
                "type": "sos_alert",
                "alert_id": str(alert.id),
                "alert_type": alert.alert_type,
                "lat": float(alert.alert_lat),
                "lng": float(alert.alert_long),
                "status": alert.status,
                "triggered_at": alert.triggered_at.isoformat(),
                "raised_by": str(alert.raised_by_id),
                "notified_count": alert.notified_count,
            })
        except Exception as e:
            # Channels may not be configured in all environments (e.g., tests)
            logger.warning(f"Could not broadcast SOS via Channels: {e}")

    @staticmethod
    def resolve_alert(alert: SOSAlert, resolved_by: User) -> SOSAlert:
        """
        Resolve an SOS alert.

        Args:
            alert: SOSAlert to resolve
            resolved_by: User resolving the alert (should be passenger or driver of ride)

        Returns:
            Updated SOSAlert with status RESOLVED.
        """
        if not alert.is_open:
            raise ValueError(f"Alert {alert.id} is not open (status: {alert.status})")

        # Verify user is participant of the ride
        ride = alert.ride
        is_participant = False
        if hasattr(resolved_by, "passenger_profile") and ride.passenger_id == resolved_by.passenger_profile.user_id:
            is_participant = True
        if hasattr(resolved_by, "driver_profile") and ride.driver_id == resolved_by.driver_profile.user_id:
            is_participant = True

        if not is_participant:
            raise PermissionError("Only ride participants can resolve the alert")

        with transaction.atomic():
            alert.status = SOSStatus.RESOLVED
            alert.resolved_at = timezone.now()
            alert.save(update_fields=["status", "resolved_at"])

            logger.info(f"SOS alert {alert.id} resolved by {resolved_by.full_name} after {alert.response_seconds}s")

            # Broadcast resolution
            SOSService._broadcast_sos_resolution(alert)

            return alert

    @staticmethod
    def _broadcast_sos_resolution(alert: SOSAlert) -> None:
        """Broadcast SOS resolution to ride WebSocket group."""
        try:
            channel_layer = get_channel_layer()
            group_name = f"ride_{alert.ride_id}"

            async_to_sync(channel_layer.group_send)(group_name, {
                "type": "sos_resolved",
                "alert_id": str(alert.id),
                "status": alert.status,
                "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
                "response_seconds": alert.response_seconds,
            })
        except Exception as e:
            logger.warning(f"Could not broadcast SOS resolution via Channels: {e}")

    @staticmethod
    def get_active_alert_for_ride(ride: Ride) -> SOSAlert | None:
        """Get the active SOS alert for a ride, if any."""
        try:
            alert = ride.sos_alert
            if alert.is_open:
                return alert
        except SOSAlert.DoesNotExist:
            pass
        return None