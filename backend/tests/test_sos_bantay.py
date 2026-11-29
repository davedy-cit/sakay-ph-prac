"""
Tests for SOS Bantay feature.
"""
import pytest
from decimal import Decimal
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from apps.safety.models import SOSAlert, TrustedContact, SOSNotification
from apps.rides.models import Ride, RideStatus, RideLeg, Location, RideModeLookup
from apps.accounts.models import User, Passenger, Driver
from apps.core.enums import UserRole, SOSStatus, DeliveryStatus, RideMode
from apps.safety.services import SOSService

pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def ride_with_participants():
    """Create a ride with passenger and driver."""
    # Passenger
    p_user = User.objects.create(
        phone="09171234567", full_name="Passenger One", user_role=UserRole.PASSENGER
    )
    passenger = Passenger.objects.create(
        user=p_user, home_address="Home", gcash_number="09171234567"
    )

    # Driver
    d_user = User.objects.create(
        phone="09181234567", full_name="Driver One", user_role=UserRole.DRIVER
    )
    driver = Driver.objects.create(
        user=d_user, license_number="LIC123", accreditation_status="VERIFIED", is_online=True
    )

    # Locations and mode
    origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
    dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
    mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)

    # Ride
    ride = Ride.objects.create(
        passenger=passenger, driver=driver, status=RideStatus.ONGOING,
        mode=mode, pickup_location=origin, dropoff_location=dest
    )
    RideLeg.objects.create(
        ride=ride, leg_no=1, mode=mode, origin_location=origin, dest_location=dest,
        fare=100.00, status=RideStatus.ONGOING
    )

    return ride, passenger, driver, p_user, d_user


@pytest.fixture
def ride_with_trusted_contacts(ride_with_participants):
    """Create a ride where passenger has trusted contacts."""
    ride, passenger, driver, p_user, d_user = ride_with_participants

    # Add trusted contacts for passenger
    contact1 = TrustedContact.objects.create(
        passenger=passenger, contact_name="Mom", contact_mobile="09191234567", relationship="Mother"
    )
    contact2 = TrustedContact.objects.create(
        passenger=passenger, contact_name="Dad", contact_mobile="09192345678", relationship="Father"
    )

    return ride, passenger, driver, p_user, d_user, [contact1, contact2]


@pytest.mark.django_db
class TestSOSAlertAPI:
    """Test SOS alert endpoints."""

    def test_raise_sos_as_passenger(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["alert_type"] == "accident"
        assert response.data["status"] == SOSStatus.NOTIFIED  # Fan-out happened
        assert response.data["ride_id"] == str(ride.id)
        assert response.data["raised_by"] == str(p_user.id)
        assert "notifications" in response.data

        # Verify alert in DB
        alert = SOSAlert.objects.get(ride=ride)
        assert alert.alert_type == "accident"
        assert alert.alert_lat == Decimal("14.5995")
        assert alert.alert_long == Decimal("120.9842")

    def test_raise_sos_as_driver(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=d_user)

        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "breakdown",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["alert_type"] == "breakdown"
        assert response.data["raised_by"] == str(d_user.id)

    def test_raise_sos_unauthorized_user(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants

        # Create unrelated user
        other_user = User.objects.create(phone="09991234567", full_name="Other")
        api_client.force_authenticate(user=other_user)

        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "not a participant" in str(response.data).lower()

    def test_raise_sos_duplicate_for_ride(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)

        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        # First raise
        response1 = api_client.post(url, data, format="json")
        assert response1.status_code == status.HTTP_201_CREATED

        # Second raise should fail
        response2 = api_client.post(url, data, format="json")
        assert response2.status_code == status.HTTP_400_BAD_REQUEST
        assert "already exists" in str(response2.data).lower()

    def test_raise_sos_invalid_coordinates(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)

        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "100",  # Invalid
            "longitude": "200",  # Invalid
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "invalid coordinates" in str(response.data).lower()

    def test_get_sos_alert_detail(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        # First raise an alert
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "harassment",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        api_client.post(url, data, format="json")

        # Get alert detail
        alert = SOSAlert.objects.get(ride=ride)
        detail_url = reverse("sos-alert-detail", kwargs={"pk": alert.id})
        response = api_client.get(detail_url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["alert_type"] == "harassment"
        assert len(response.data["notifications"]) == 2
        assert response.data["notified_count"] == 2

        # Check notification structure
        for notif in response.data["notifications"]:
            assert "contact_name" in notif
            assert "contact_mobile" in notif
            assert "delivery_status" in notif
            assert notif["delivery_status"] == DeliveryStatus.DELIVERED

    def test_resolve_sos_alert(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        # Raise alert
        url = reverse("sos-alert-list")
        data = {
            "ride_id": str(ride.id),
            "alert_type": "accident",
            "latitude": "14.5995",
            "longitude": "120.9842",
        }
        api_client.post(url, data, format="json")

        alert = SOSAlert.objects.get(ride=ride)
        assert alert.is_open is True

        # Resolve as passenger
        resolve_url = reverse("sos-alert-resolve", kwargs={"pk": alert.id})
        response = api_client.post(resolve_url, {}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == SOSStatus.RESOLVED
        assert response.data["resolved_at"] is not None
        assert response.data["response_seconds"] is not None

        # Verify in DB
        alert.refresh_from_db()
        assert alert.status == SOSStatus.RESOLVED
        assert alert.resolved_at is not None

    def test_resolve_sos_by_driver(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts

        # Raise as passenger
        api_client.force_authenticate(user=p_user)
        url = reverse("sos-alert-list")
        data = {"ride_id": str(ride.id), "alert_type": "accident", "latitude": "14.5995", "longitude": "120.9842"}
        api_client.post(url, data, format="json")

        alert = SOSAlert.objects.get(ride=ride)

        # Resolve as driver
        api_client.force_authenticate(user=d_user)
        resolve_url = reverse("sos-alert-resolve", kwargs={"pk": alert.id})
        response = api_client.post(resolve_url, {}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == SOSStatus.RESOLVED

    def test_resolve_sos_unauthorized(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts

        # Raise as passenger
        api_client.force_authenticate(user=p_user)
        url = reverse("sos-alert-list")
        data = {"ride_id": str(ride.id), "alert_type": "accident", "latitude": "14.5995", "longitude": "120.9842"}
        api_client.post(url, data, format="json")

        alert = SOSAlert.objects.get(ride=ride)

        # Try to resolve as unrelated user
        other_user = User.objects.create(phone="09991234567", full_name="Other")
        api_client.force_authenticate(user=other_user)
        resolve_url = reverse("sos-alert-resolve", kwargs={"pk": alert.id})
        response = api_client.post(resolve_url, {}, format="json")

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_active_sos_for_ride(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        # Raise alert
        url = reverse("sos-alert-list")
        data = {"ride_id": str(ride.id), "alert_type": "accident", "latitude": "14.5995", "longitude": "120.9842"}
        api_client.post(url, data, format="json")

        # Get by ride
        by_ride_url = reverse("sos-alert-by-ride", kwargs={"ride_id": ride.id})
        response = api_client.get(by_ride_url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["alert_type"] == "accident"

    def test_get_active_sos_for_ride_none(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)

        by_ride_url = reverse("sos-alert-by-ride", kwargs={"ride_id": ride.id})
        response = api_client.get(by_ride_url)

        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestTrustedContactAPI:
    """Test trusted contact CRUD endpoints."""

    def test_list_trusted_contacts(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        url = reverse("trusted-contact-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)  # Handle pagination
        assert len(results) == 2
        names = {c["contact_name"] for c in results}
        assert names == {"Mom", "Dad"}

    def test_create_trusted_contact(self, api_client, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants
        api_client.force_authenticate(user=p_user)

        url = reverse("trusted-contact-list")
        data = {
            "contact_name": "Sister",
            "contact_mobile": "09193456789",
            "relationship": "Sister",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["contact_name"] == "Sister"
        assert response.data["contact_mobile"] == "09193456789"

        # Verify in DB
        contact = TrustedContact.objects.get(contact_mobile="09193456789")
        assert contact.passenger == passenger

    def test_create_trusted_contact_duplicate_mobile(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        url = reverse("trusted-contact-list")
        data = {
            "contact_name": "Mom Again",
            "contact_mobile": "09191234567",  # Already exists
            "relationship": "Mother",
        }
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_update_trusted_contact(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        contact = contacts[0]
        url = reverse("trusted-contact-detail", kwargs={"pk": contact.id})
        data = {"contact_name": "Mom Updated", "relationship": "Mom"}
        response = api_client.patch(url, data, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["contact_name"] == "Mom Updated"

        contact.refresh_from_db()
        assert contact.contact_name == "Mom Updated"

    def test_delete_trusted_contact(self, api_client, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts
        api_client.force_authenticate(user=p_user)

        contact = contacts[0]
        url = reverse("trusted-contact-detail", kwargs={"pk": contact.id})
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert TrustedContact.objects.filter(id=contact.id).count() == 0

    def test_trusted_contact_isolation(self, api_client, ride_with_participants):
        """Passengers cannot see each other's contacts."""
        ride, passenger, driver, p_user, d_user = ride_with_participants

        # Create another passenger with contacts
        other_p_user = User.objects.create(phone="09179999999", full_name="Other Passenger", user_role=UserRole.PASSENGER)
        other_passenger = Passenger.objects.create(user=other_p_user, home_address="H", gcash_number="09179999999")
        TrustedContact.objects.create(passenger=other_passenger, contact_name="Friend", contact_mobile="09198888888")

        # Auth as first passenger
        api_client.force_authenticate(user=p_user)
        url = reverse("trusted-contact-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)  # Handle pagination
        assert len(results) == 0  # No contacts for this passenger yet


@pytest.mark.django_db
class TestSOSService:
    """Unit tests for SOSService domain logic."""

    def test_raise_alert_creates_notifications(self, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts

        alert = SOSService.raise_alert(
            raised_by=p_user,
            ride=ride,
            alert_type="accident",
            lat=Decimal("14.5995"),
            lng=Decimal("120.9842"),
        )

        assert alert.status == SOSStatus.NOTIFIED
        assert alert.notified_count == 2

        notifications = SOSNotification.objects.filter(alert=alert)
        assert notifications.count() == 2
        for n in notifications:
            assert n.delivery_status == DeliveryStatus.DELIVERED

    def test_raise_alert_no_contacts(self, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants

        alert = SOSService.raise_alert(
            raised_by=p_user,
            ride=ride,
            alert_type="breakdown",
            lat=Decimal("14.5995"),
            lng=Decimal("120.9842"),
        )

        assert alert.status == SOSStatus.TRIGGERED  # No contacts → stays TRIGGERED
        assert alert.notified_count == 0

    def test_resolve_alert(self, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts

        alert = SOSService.raise_alert(p_user, ride, "accident", Decimal("14.5995"), Decimal("120.9842"))
        assert alert.is_open is True

        resolved = SOSService.resolve_alert(alert, p_user)

        assert resolved.status == SOSStatus.RESOLVED
        assert resolved.resolved_at is not None
        assert resolved.response_seconds is not None
        assert resolved.is_open is False

    def test_resolve_alert_not_participant(self, ride_with_trusted_contacts):
        ride, passenger, driver, p_user, d_user, contacts = ride_with_trusted_contacts

        alert = SOSService.raise_alert(p_user, ride, "accident", Decimal("14.5995"), Decimal("120.9842"))

        other_user = User.objects.create(phone="09991234567", full_name="Other")

        with pytest.raises(PermissionError):
            SOSService.resolve_alert(alert, other_user)

    def test_get_active_alert_for_ride(self, ride_with_participants):
        ride, passenger, driver, p_user, d_user = ride_with_participants

        # No alert initially
        assert SOSService.get_active_alert_for_ride(ride) is None

        # Raise alert
        alert = SOSService.raise_alert(p_user, ride, "accident", Decimal("14.5995"), Decimal("120.9842"))
        assert SOSService.get_active_alert_for_ride(ride) == alert

        # Resolve alert
        SOSService.resolve_alert(alert, p_user)
        assert SOSService.get_active_alert_for_ride(ride) is None  # Resolved = not open