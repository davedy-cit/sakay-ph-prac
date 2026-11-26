"""
Tests for Channels trip tracking consumer and simulate_driver command.
"""
import json
import uuid
import pytest
from channels.testing import WebsocketCommunicator
from channels.layers import get_channel_layer
from django.test import override_settings
from apps.rides.consumers import TripTrackingConsumer
from apps.rides.models import Ride, RideLeg, RideStatus, TripTracking, RideModeLookup
from apps.accounts.models import Passenger, Driver, User
from apps.core.enums import UserRole, RideMode
from decimal import Decimal
from asgiref.sync import sync_to_async
from rest_framework.authtoken.models import Token

# Import the full ASGI application with URL routing
from config.asgi import application


# Use in-memory channel layer for tests
@pytest.fixture(autouse=True)
def use_in_memory_channel_layer(settings):
    settings.CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        }
    }


# Create ride mode lookup data for tests
@pytest.fixture(autouse=True, scope="session")
def create_ride_modes(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.CAR,
            defaults={
                "mode_name": "Car",
                "base_fare": Decimal("40.00"),
                "per_km_rate": Decimal("13.50"),
                "seat_capacity": 4,
                "is_shared": False,
            }
        )
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.JEEPNEY,
            defaults={
                "mode_name": "Jeepney",
                "base_fare": Decimal("12.00"),
                "per_km_rate": Decimal("2.50"),
                "seat_capacity": 20,
                "is_shared": True,
            }
        )
        RideModeLookup.objects.get_or_create(
            mode_code=RideMode.TRICYCLE,
            defaults={
                "mode_name": "Tricycle",
                "base_fare": Decimal("20.00"),
                "per_km_rate": Decimal("8.00"),
                "seat_capacity": 3,
                "is_shared": False,
            }
        )


def _unique_phone(prefix: str) -> str:
    """Generate a unique Philippine mobile number for testing (max 15 chars)."""
    # prefix is like "p1" or "sp1" - use first 6 chars of uuid
    suffix = uuid.uuid4().hex[:6]
    # "09" + prefix (max 5) + suffix (6) = max 13 chars, well under 15
    return f"09{prefix[:5]}{suffix}"


@pytest.mark.django_db
@pytest.mark.asyncio
class TestTripTrackingConsumer:
    """WebSocket consumer authentication and message handling."""

    async def _create_ride_with_users(self, phone_prefix: str = "p1"):
        """Helper to create a ride with passenger and driver."""
        # Passenger - uses User as PK (class-table inheritance)
        p_phone = _unique_phone(phone_prefix)
        p_user = await User.objects.acreate(
            phone=p_phone, full_name=f"Passenger {phone_prefix}", user_role=UserRole.PASSENGER
        )
        passenger = await Passenger.objects.acreate(
            user=p_user, home_address="Home", gcash_number=p_phone
        )

        # Driver
        d_phone = _unique_phone(f"d{phone_prefix}")
        d_user = await User.objects.acreate(
            phone=d_phone, full_name=f"Driver {phone_prefix}", user_role=UserRole.DRIVER
        )
        driver = await Driver.objects.acreate(
            user=d_user, license_number=f"LIC{phone_prefix[:5]}",
            accreditation_status="VERIFIED", is_online=True
        )

        # Locations and mode (needed for Ride)
        from apps.rides.models import Location, RideModeLookup
        origin = await Location.objects.acreate(
            latitude=14.5995, longitude=120.9842, city="Manila"
        )
        dest = await Location.objects.acreate(
            latitude=14.5547, longitude=121.0244, city="Makati"
        )
        mode = await RideModeLookup.objects.aget(mode_code="CAR")

        # Ride - requires mode, pickup_location, dropoff_location
        ride = await Ride.objects.acreate(
            passenger=passenger,
            driver=driver,
            status=RideStatus.MATCHED,
            mode=mode,
            pickup_location=origin,
            dropoff_location=dest,
        )

        # Leg
        await RideLeg.objects.acreate(
            ride=ride, leg_no=1, mode=mode,
            origin_location=origin, dest_location=dest,
            fare=100.00, status=RideStatus.MATCHED
        )

        return ride, passenger, driver, p_user, d_user

    async def _create_token(self, user):
        """Create DRF token for user (sync operation wrapped)."""
        return await sync_to_async(Token.objects.create)(user=user)

    async def test_connect_with_valid_token_as_passenger(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users("p1")
        token = await self._create_token(p_user)

        communicator = WebsocketCommunicator(
            application,
            f"/ws/tracking/{ride.id}/?token={token.key}"
        )
        connected, subprotocol = await communicator.connect()
        assert connected is True

        # Should receive initial state
        response = await communicator.receive_json_from()
        assert response["type"] == "state"
        assert response["status"] == "MATCHED"

        await communicator.disconnect()

    async def test_connect_with_valid_token_as_driver(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users("d1")
        token = await self._create_token(d_user)

        communicator = WebsocketCommunicator(
            application,
            f"/ws/tracking/{ride.id}/?token={token.key}"
        )
        connected, _ = await communicator.connect()
        assert connected is True
        await communicator.disconnect()

    async def test_reject_invalid_token(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users("inv1")

        communicator = WebsocketCommunicator(
            application,
            f"/ws/tracking/{ride.id}/?token=invalid"
        )
        connected, _ = await communicator.connect()
        assert connected is False

    async def test_reject_unauthorized_user(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users("u1")

        # Create a third user not related to the ride
        other_phone = _unique_phone("oth")
        other_user = await User.objects.acreate(
            phone=other_phone, full_name="Other User"
        )
        token = await self._create_token(other_user)

        communicator = WebsocketCommunicator(
            application,
            f"/ws/tracking/{ride.id}/?token={token.key}"
        )
        connected, _ = await communicator.connect()
        assert connected is False

    async def test_driver_can_send_position(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users("dp1")
        token = await self._create_token(d_user)

        communicator = WebsocketCommunicator(
            application,
            f"/ws/tracking/{ride.id}/?token={token.key}"
        )
        await communicator.connect()

        # Consume initial state message
        await communicator.receive_json_from()

        # Send position
        await communicator.send_json_to({
            "type": "position",
            "lat": 14.6000,
            "lng": 120.9850
        })

        # Should receive broadcast back
        response = await communicator.receive_json_from()
        assert response["type"] == "position"
        assert response["lat"] == 14.6000
        assert response["lng"] == 120.9850
        assert "ts" in response

        # Should be persisted in DB
        trackings = await TripTracking.objects.filter(ride=ride).acount()
        assert trackings == 1

        await communicator.disconnect()

    async def test_passenger_cannot_send_position(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users("pp1")
        token = await self._create_token(p_user)

        communicator = WebsocketCommunicator(
            application,
            f"/ws/tracking/{ride.id}/?token={token.key}"
        )
        await communicator.connect()

        # Consume initial state message
        await communicator.receive_json_from()

        # Passenger tries to send position
        await communicator.send_json_to({
            "type": "position",
            "lat": 14.6000,
            "lng": 120.9850
        })

        # Should receive error
        response = await communicator.receive_json_from()
        assert response["type"] == "error"
        assert response["code"] == "FORBIDDEN"

        await communicator.disconnect()

    async def test_invalid_position_rejected(self):
        ride, passenger, driver, p_user, d_user = await self._create_ride_with_users("ip1")
        token = await self._create_token(d_user)

        communicator = WebsocketCommunicator(
            application,
            f"/ws/tracking/{ride.id}/?token={token.key}"
        )
        await communicator.connect()

        # Consume initial state message
        await communicator.receive_json_from()

        # Missing lat/lng
        await communicator.send_json_to({"type": "position"})
        response = await communicator.receive_json_from()
        assert response["type"] == "error"
        assert response["code"] == "INVALID_POSITION"

        # Out of range
        await communicator.send_json_to({"type": "position", "lat": 100, "lng": 200})
        response = await communicator.receive_json_from()
        assert response["type"] == "error"
        assert response["code"] == "INVALID_POSITION"

        await communicator.disconnect()


@pytest.mark.django_db(transaction=True)
class TestSimulateDriverCommand:
    """Test the simulate_driver management command."""

    def test_simulate_driver_happy_path(self):
        """Run simulate_driver on a simple 1-leg ride."""
        from django.core.management import call_command
        from io import StringIO
        from apps.rides.models import Location, RideModeLookup

        # Setup - use unique phones
        p_phone = _unique_phone("sp1")
        p_user = User.objects.create(phone=p_phone, full_name="P1", user_role=UserRole.PASSENGER)
        passenger = Passenger.objects.create(user=p_user, home_address="H", gcash_number=p_phone)

        d_phone = _unique_phone("sd1")
        d_user = User.objects.create(phone=d_phone, full_name="D1", user_role=UserRole.DRIVER)
        driver = Driver.objects.create(user=d_user, license_number="L1", accreditation_status="VERIFIED", is_online=True)

        mode = RideModeLookup.objects.get(mode_code="CAR")
        origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
        dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")

        ride = Ride.objects.create(
            passenger=passenger, driver=driver, status=RideStatus.MATCHED,
            mode=mode, pickup_location=origin, dropoff_location=dest
        )
        RideLeg.objects.create(ride=ride, leg_no=1, mode=mode, origin_location=origin, dest_location=dest, fare=100, status=RideStatus.MATCHED)

        # Run command with minimal steps/interval for speed
        # Use driver.user_id (the User PK) as driver-id
        out = StringIO()
        call_command("simulate_driver", str(ride.id), f"--driver-id={driver.user_id}", "--interval=0.01", "--steps=2", "--dwell=0.01", stdout=out)

        output = out.getvalue()
        assert "COMPLETED" in output

        ride.refresh_from_db()
        assert ride.status == RideStatus.COMPLETED

        leg = ride.legs.get(leg_no=1)
        assert leg.status == RideStatus.COMPLETED

        # TripTracking records should exist
        assert TripTracking.objects.filter(ride=ride).count() >= 3  # origin + intermediate + dest

    def test_simulate_driver_with_pakyawan_group(self):
        """Run simulate_driver on a ride with a Pakyawan group."""
        from django.core.management import call_command
        from io import StringIO
        from apps.rides.models import Location, RideModeLookup, PakyawanGroup
        from decimal import Decimal

        # Setup - use get_or_create for modes since transaction=True resets DB
        mode, _ = RideModeLookup.objects.get_or_create(
            mode_code="JEEPNEY",
            defaults={
                "mode_name": "Jeepney",
                "base_fare": Decimal("12.00"),
                "per_km_rate": Decimal("2.50"),
                "seat_capacity": 20,
                "is_shared": True,
            }
        )

        p_phone = _unique_phone("sp2")
        p_user = User.objects.create(phone=p_phone, full_name="P2", user_role=UserRole.PASSENGER)
        passenger = Passenger.objects.create(user=p_user, home_address="H", gcash_number=p_phone)

        d_phone = _unique_phone("sd2")
        d_user = User.objects.create(phone=d_phone, full_name="D2", user_role=UserRole.DRIVER)
        driver = Driver.objects.create(user=d_user, license_number="L2", accreditation_status="VERIFIED", is_online=True)

        origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
        dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")

        ride = Ride.objects.create(
            passenger=passenger, driver=driver, status=RideStatus.MATCHED, is_pakyawan=True,
            mode=mode, pickup_location=origin, dropoff_location=dest
        )
        RideLeg.objects.create(ride=ride, leg_no=1, mode=mode, origin_location=origin, dest_location=dest, fare=50, status=RideStatus.MATCHED, is_pakyawan=True)

        # Create Pakyawan group
        group = PakyawanGroup.objects.create(
            ride=ride, leg_no=1, direction="Northbound EDSA", max_seats=4, matched_seats=2,
            group_status="DISPATCHED"
        )

        out = StringIO()
        call_command("simulate_driver", str(ride.id), f"--driver-id={driver.user_id}", "--interval=0.01", "--steps=2", "--dwell=0.01", stdout=out)

        output = out.getvalue()
        assert "COMPLETED" in output
        assert "Pakyawan" in output

        group.refresh_from_db()
        assert group.group_status == "COMPLETED"
        assert group.matched_seats == group.max_seats


@pytest.mark.django_db
class TestTripTrackingModel:
    """Basic model tests for TRIP_TRACKING."""

    def test_create_tracking(self):
        from apps.rides.models import Location, RideModeLookup

        p_phone = _unique_phone("tp1")
        p_user = User.objects.create(phone=p_phone, full_name="P3", user_role=UserRole.PASSENGER)
        passenger = Passenger.objects.create(user=p_user, home_address="H", gcash_number=p_phone)

        d_phone = _unique_phone("td1")
        d_user = User.objects.create(phone=d_phone, full_name="D3", user_role=UserRole.DRIVER)
        driver = Driver.objects.create(user=d_user, license_number="L3", accreditation_status="VERIFIED", is_online=True)

        mode = RideModeLookup.objects.get(mode_code="CAR")
        origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
        dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")

        ride = Ride.objects.create(
            passenger=passenger, driver=driver,
            mode=mode, pickup_location=origin, dropoff_location=dest
        )

        tracking = TripTracking.objects.create(
            ride=ride, latitude=14.5995, longitude=120.9842
        )

        assert tracking.track_id is not None
        assert tracking.ride == ride
        assert tracking.latitude == 14.5995
        assert tracking.longitude == 120.9842
        assert tracking.recorded_at is not None

    def test_tracking_ordering(self):
        """TRIP_TRACKING.Meta.ordering = ['ride', 'recorded_at'] (ascending)"""
        from apps.rides.models import Location, RideModeLookup
        import time

        p_phone = _unique_phone("tp2")
        p_user = User.objects.create(phone=p_phone, full_name="P4", user_role=UserRole.PASSENGER)
        passenger = Passenger.objects.create(user=p_user, home_address="H", gcash_number=p_phone)

        d_phone = _unique_phone("td2")
        d_user = User.objects.create(phone=d_phone, full_name="D4", user_role=UserRole.DRIVER)
        driver = Driver.objects.create(user=d_user, license_number="L4", accreditation_status="VERIFIED", is_online=True)

        mode = RideModeLookup.objects.get(mode_code="CAR")
        origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
        dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")

        ride = Ride.objects.create(
            passenger=passenger, driver=driver,
            mode=mode, pickup_location=origin, dropoff_location=dest
        )

        t1 = TripTracking.objects.create(ride=ride, latitude=14.0, longitude=120.0)
        time.sleep(0.01)
        t2 = TripTracking.objects.create(ride=ride, latitude=14.1, longitude=120.1)
        time.sleep(0.01)
        t3 = TripTracking.objects.create(ride=ride, latitude=14.2, longitude=120.2)

        trackings = list(TripTracking.objects.filter(ride=ride))
        # Default ordering is ascending by recorded_at (oldest first)
        assert trackings[0].track_id == t1.track_id  # oldest first
        assert trackings[1].track_id == t2.track_id
        assert trackings[2].track_id == t3.track_id  # newest last