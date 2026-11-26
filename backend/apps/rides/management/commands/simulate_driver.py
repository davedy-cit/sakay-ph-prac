"""
Management command to simulate a driver moving through a multi-leg ride.

Usage:
    python manage.py simulate_driver <ride_id> --driver-id <driver_uuid> [--interval 2] [--steps 5]

Behavior:
- Loads the ride and all its legs (ordered by leg_no)
- For each leg:
    1. Sets ride/leg status to DRIVER_EN_ROUTE
    2. Interpolates positions from leg origin → destination
    3. Emits position updates via Channels group_send
    4. On arrival: sets leg status to ONGOING
    5. After dwell time: sets leg status to COMPLETED
- After final leg: sets ride status to COMPLETED
- Handles Pakyawan groups: when leg has a Pakyawan group, simulates
  picking up additional passengers at the group's direction waypoint
"""
import asyncio
import time
from decimal import Decimal
from uuid import UUID
from asgiref.sync import sync_to_async

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from channels.layers import get_channel_layer

from apps.rides.models import Ride, RideLeg, RideStatus, PakyawanGroup
from apps.accounts.models import Driver


def interpolate_points(lat1, lng1, lat2, lng2, steps):
    """Generate intermediate lat/lng points between two coordinates."""
    points = []
    for i in range(steps + 1):
        t = i / steps
        lat = lat1 + (lat2 - lat1) * t
        lng = lng1 + (lng2 - lng1) * t
        points.append((lat, lng))
    return points


# Sync-to-async helpers for DB operations - batch updates per leg to avoid SQLite locking
@sync_to_async
def _update_leg_status(leg, status):
    leg.status = status
    leg.save(update_fields=["status"])


@sync_to_async
def _update_ride_status(ride, status):
    ride.status = status
    ride.save(update_fields=["status"])


@sync_to_async
def _get_pakyawan_group(ride_id, leg_no):
    return PakyawanGroup.objects.get(ride_id=ride_id, leg_no=leg_no)


@sync_to_async
def _complete_pakyawan_group(pakyawan_group):
    pakyawan_group.group_status = "COMPLETED"
    pakyawan_group.matched_seats = pakyawan_group.max_seats
    pakyawan_group.save(update_fields=["group_status", "matched_seats"])


@sync_to_async
def _set_leg_en_route(leg, ride):
    leg.status = RideStatus.DRIVER_EN_ROUTE
    leg.save(update_fields=["status"])
    ride.status = RideStatus.DRIVER_EN_ROUTE
    ride.save(update_fields=["status"])


@sync_to_async
def _set_leg_ongoing(leg, ride):
    leg.status = RideStatus.ONGOING
    leg.save(update_fields=["status"])
    ride.status = RideStatus.ONGOING
    ride.save(update_fields=["status"])


@sync_to_async
def _set_leg_completed(leg):
    leg.status = RideStatus.COMPLETED
    leg.save(update_fields=["status"])


@sync_to_async
def _set_ride_completed(ride):
    ride.status = RideStatus.COMPLETED
    ride.save(update_fields=["status"])


@sync_to_async
def _save_position(ride, lat, lng):
    """Save position to TRIP_TRACKING."""
    from apps.rides.models import TripTracking
    TripTracking.objects.create(ride=ride, latitude=lat, longitude=lng)


class Command(BaseCommand):
    help = "Simulate a driver driving through all legs of a ride"

    def add_arguments(self, parser):
        parser.add_argument("ride_id", type=str, help="Ride UUID")
        parser.add_argument("--driver-id", type=str, required=True, help="Driver UUID (User PK)")
        parser.add_argument("--interval", type=float, default=2.0, help="Seconds between position updates")
        parser.add_argument("--steps", type=int, default=10, help="Interpolation steps per leg")
        parser.add_argument("--dwell", type=float, default=3.0, help="Seconds to wait at each stop")

    def handle(self, *args, **options):
        ride_id = options["ride_id"]
        driver_id = options["driver_id"]
        interval = options["interval"]
        steps = options["steps"]
        dwell = options["dwell"]

        try:
            ride_uuid = UUID(ride_id)
            driver_uuid = UUID(driver_id)
        except ValueError:
            raise CommandError("ride_id and driver-id must be valid UUIDs")

        # Validate ride and driver
        # Ride PK is 'id' (db_column="ride_id")
        try:
            ride = Ride.objects.select_related("driver", "passenger").get(id=ride_uuid)
        except Ride.DoesNotExist:
            raise CommandError(f"Ride {ride_id} not found")

        # Driver PK is 'user' (db_column="driver_id") - lookup by user_id
        try:
            driver = Driver.objects.get(user_id=driver_uuid)
        except Driver.DoesNotExist:
            raise CommandError(f"Driver {driver_id} not found")

        # Compare ride.driver (FK to Driver) with driver user PK
        if ride.driver_id != driver_uuid:
            raise CommandError(f"Driver {driver_id} is not assigned to ride {ride_id}")

        if ride.status in [RideStatus.COMPLETED, RideStatus.CANCELLED]:
            raise CommandError(f"Ride {ride_id} is already {ride.status}")

        legs = list(ride.legs.select_related("mode", "origin_location", "dest_location").order_by("leg_no"))
        if not legs:
            raise CommandError(f"Ride {ride_id} has no legs")

        self.stdout.write(f"Starting simulation for ride {ride_id} ({len(legs)} leg(s))")
        self.stdout.write(f"Driver: {driver.user.full_name} ({driver_id})")
        self.stdout.write(f"Interval: {interval}s, Steps per leg: {steps}, Dwell: {dwell}s")

        # Get channel layer for broadcasting
        channel_layer = get_channel_layer()
        group_name = f"ride_{ride_id}"

        async def broadcast_position(lat, lng, leg_no, status):
            """Send position update to WebSocket group."""
            await channel_layer.group_send(group_name, {
                "type": "position_update",
                "lat": lat,
                "lng": lng,
                "ts": time.time(),
            })
            # Also send state change if status differs
            await channel_layer.group_send(group_name, {
                "type": "state_change",
                "status": status,
                "leg_no": leg_no,
            })

        async def run_simulation():
            for leg in legs:
                leg_no = leg.leg_no
                self.stdout.write(f"\n=== Leg {leg_no}: {leg.mode.mode_code} ===")
                self.stdout.write(f"  Origin: ({leg.origin_location.latitude}, {leg.origin_location.longitude})")
                self.stdout.write(f"  Dest:   ({leg.dest_location.latitude}, {leg.dest_location.longitude})")

                # Check for Pakyawan group on this leg
                pakyawan_group = None
                try:
                    pakyawan_group = await _get_pakyawan_group(ride_id, leg_no)
                    self.stdout.write(f"  Pakyawan group: {pakyawan_group.id} ({pakyawan_group.matched_seats}/{pakyawan_group.max_seats} seats)")
                except PakyawanGroup.DoesNotExist:
                    pass

                # 1. DRIVER_EN_ROUTE to origin (batched)
                await _set_leg_en_route(leg, ride)

                await broadcast_position(
                    float(leg.origin_location.latitude),
                    float(leg.origin_location.longitude),
                    leg_no,
                    RideStatus.DRIVER_EN_ROUTE,
                )
                await _save_position(ride, float(leg.origin_location.latitude), float(leg.origin_location.longitude))

                # Interpolate from origin → destination
                origin_lat = float(leg.origin_location.latitude)
                origin_lng = float(leg.origin_location.longitude)
                dest_lat = float(leg.dest_location.latitude)
                dest_lng = float(leg.dest_location.longitude)

                points = interpolate_points(origin_lat, origin_lng, dest_lat, dest_lng, steps)

                for i, (lat, lng) in enumerate(points):
                    await broadcast_position(lat, lng, leg_no, RideStatus.DRIVER_EN_ROUTE)
                    await _save_position(ride, lat, lng)
                    if i < len(points) - 1:  # Don't sleep after final point
                        await asyncio.sleep(interval)

                # 2. Arrived at destination → ONGOING (batched)
                await _set_leg_ongoing(leg, ride)

                await broadcast_position(dest_lat, dest_lng, leg_no, RideStatus.ONGOING)
                await _save_position(ride, dest_lat, dest_lng)

                # If Pakyawan group exists, simulate pickup at direction waypoint
                if pakyawan_group and pakyawan_group.group_status == "DISPATCHED":
                    self.stdout.write(f"  Simulating Pakyawan pickup at direction waypoint...")
                    await _complete_pakyawan_group(pakyawan_group)

                # Dwell at stop
                await asyncio.sleep(dwell)

                # 3. Leg COMPLETED
                await _set_leg_completed(leg)

                await broadcast_position(dest_lat, dest_lng, leg_no, RideStatus.COMPLETED)
                await _save_position(ride, dest_lat, dest_lng)

                self.stdout.write(f"  Leg {leg_no} COMPLETED")

            # All legs done → ride COMPLETED
            await _set_ride_completed(ride)

            await broadcast_position(dest_lat, dest_lng, None, RideStatus.COMPLETED)
            await _save_position(ride, dest_lat, dest_lng)
            self.stdout.write(f"\n✅ Ride {ride_id} COMPLETED")

        # Run the async simulation
        asyncio.run(run_simulation())