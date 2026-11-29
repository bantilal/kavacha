from django.urls import path
from .views import invite_validate, invite_download_authorize
from .enrollment_views import enrollment_start, enrollment_otp_send, enrollment_otp_verify, enrollment_challenge, enrollment_complete, enrollment_consent, claim_credentials

urlpatterns = [
    path('invite/validate/', invite_validate, name='invite-validate'),
    path('download/authorize/', invite_download_authorize, name='invite-download-authorize'),
    path('start/', enrollment_start, name='enrollment-start'),
    path('otp/send/', enrollment_otp_send, name='enrollment-otp-send'),
    path('otp/verify/', enrollment_otp_verify, name='enrollment-otp-verify'),
    path('challenge/', enrollment_challenge, name='enrollment-challenge'),
    path('complete/', enrollment_complete, name='enrollment-complete'),
    path('consent/', enrollment_consent, name='enrollment-consent'),
    path('claim-credentials/', claim_credentials, name='enrollment-claim-credentials'),
]
