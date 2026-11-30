from django.urls import path

from .views import (
    AdminApprovedAppDetailView, AdminApprovedAppsView, AdminDataRequestActionView,
    AdminDataRequestView, AdminMonitoringSummaryView, AdminRetentionView,
)

urlpatterns = [
    path('monitoring/summary/', AdminMonitoringSummaryView.as_view(), name='admin-monitoring-summary'),
    path('monitoring/approved-apps/', AdminApprovedAppsView.as_view(), name='admin-approved-apps'),
    path('monitoring/approved-apps/<int:pk>/', AdminApprovedAppDetailView.as_view(), name='admin-approved-app-detail'),
    path('privacy/requests/', AdminDataRequestView.as_view(), name='admin-privacy-requests'),
    path('privacy/requests/<uuid:pk>/<str:action>/', AdminDataRequestActionView.as_view(), name='admin-privacy-request-action'),
    path('privacy/retention/', AdminRetentionView.as_view(), name='admin-privacy-retention'),
]
