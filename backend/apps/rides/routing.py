"""
WebSocket URL routing for rides app.
"""
from django.urls import re_path
from apps.rides.consumers import TripTrackingConsumer

websocket_urlpatterns = [
    re_path(r"ws/tracking/(?P<ride_id>[0-9a-f-]+)/$", TripTrackingConsumer.as_asgi()),
]