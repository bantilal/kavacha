from django.urls import path

from .views import DeviceAssistActiveView, DeviceAssistConsentView, DeviceAssistPendingView, DeviceAssistStopView

urlpatterns = [
    path('remote-assist/pending/', DeviceAssistPendingView.as_view(), name='device-assist-pending'),
    path('remote-assist/consent/', DeviceAssistConsentView.as_view(), name='device-assist-consent'),
    path('remote-assist/stop/', DeviceAssistStopView.as_view(), name='device-assist-stop'),
    path('remote-assist/active/', DeviceAssistActiveView.as_view(), name='device-assist-active'),
]
