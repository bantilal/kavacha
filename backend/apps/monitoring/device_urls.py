from django.urls import path

from .views import DevicePrivacyRequestView, MonitoringConfigView, MonitoringPauseView, WorkUsageView

urlpatterns = [
    path('monitoring/config/', MonitoringConfigView.as_view(), name='device-monitoring-config'),
    path('monitoring/pause/', MonitoringPauseView.as_view(), name='device-monitoring-pause'),
    path('monitoring/usage/', WorkUsageView.as_view(), name='device-work-usage'),
    path('privacy/requests/', DevicePrivacyRequestView.as_view(), name='device-privacy-requests'),
]
