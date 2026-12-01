from django.urls import path

from .update_views import AppUpdateCheckView, AppUpdateDownloadView

urlpatterns = [
    path('app/updates/check/', AppUpdateCheckView.as_view(), name='app-update-check'),
    path('app/updates/download/', AppUpdateDownloadView.as_view(), name='app-update-download'),
]
