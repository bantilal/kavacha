from django.urls import path

from .update_views import AdminUpdateStatusView

urlpatterns = [
    path('updates/status/', AdminUpdateStatusView.as_view(), name='admin-update-status'),
]
