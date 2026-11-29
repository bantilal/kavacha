from django.urls import path
from .views import invite_validate, invite_download_authorize

urlpatterns = [
    path('invite/validate/', invite_validate, name='invite-validate'),
    path('download/authorize/', invite_download_authorize, name='invite-download-authorize'),
]
