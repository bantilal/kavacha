from django.urls import path
from .enrollment_views import device_status
from .device_views import DeviceEventsView, DeviceHeartbeatView, DevicePushTokenView

urlpatterns = [
    path('status/', device_status, name='device-status'),
    path('events/', DeviceEventsView.as_view(), name='device-events'),
    path('heartbeat/', DeviceHeartbeatView.as_view(), name='device-heartbeat'),
    path('push-token/', DevicePushTokenView.as_view(), name='device-push-token'),
]
