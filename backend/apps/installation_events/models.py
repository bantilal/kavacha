import uuid
from django.db import models
from apps.devices.models import DeviceAssignment


class InstallationEvent(models.Model):
    class EventType(models.TextChoices):
        INVITATION_CREATED = 'INVITATION_CREATED', 'Invitation created'
        LINK_OPENED = 'LINK_OPENED', 'Link opened'
        DOWNLOAD_AUTHORIZED = 'DOWNLOAD_AUTHORIZED', 'Download authorized'
        INVITATION_REVOKED = 'INVITATION_REVOKED', 'Invitation revoked'
        INVITATION_EXPIRED_ATTEMPT = 'INVITATION_EXPIRED_ATTEMPT', 'Invitation expired attempt'
        # Phase 3
        FIRST_LAUNCH = 'FIRST_LAUNCH', 'First launch'
        OTP_SENT = 'OTP_SENT', 'OTP sent'
        OTP_VERIFIED = 'OTP_VERIFIED', 'OTP verified'
        OTP_FAILED = 'OTP_FAILED', 'OTP failed'
        KEY_VERIFIED = 'KEY_VERIFIED', 'Key verified'
        VERIFICATION_FAILED = 'VERIFICATION_FAILED', 'Verification failed'
        CONSENT_ACCEPTED = 'CONSENT_ACCEPTED', 'Consent accepted'
        AWAITING_APPROVAL = 'AWAITING_APPROVAL', 'Awaiting approval'
        ENROLLMENT_APPROVED = 'ENROLLMENT_APPROVED', 'Enrollment approved'
        ENROLLMENT_REJECTED = 'ENROLLMENT_REJECTED', 'Enrollment rejected'
        ENROLLMENT_COMPLETED = 'ENROLLMENT_COMPLETED', 'Enrollment completed'
        # Phase 4 (device-reported only; devices can never report verified/active)
        DOWNLOAD_COMPLETED = 'DOWNLOAD_COMPLETED', 'Download completed'
        INSTALL_ERROR = 'INSTALL_ERROR', 'Install error'
        UPDATE_INSTALLED = 'UPDATE_INSTALLED', 'Update installed'
        APP_OPENED = 'APP_OPENED', 'App opened'
        # Phase 5 (work-scope monitoring and privacy requests)
        MONITORING_PAUSED = 'MONITORING_PAUSED', 'Monitoring paused by employee'
        MONITORING_RESUMED = 'MONITORING_RESUMED', 'Monitoring resumed by employee'
        WORK_USAGE_SYNCED = 'WORK_USAGE_SYNCED', 'Approved work-app usage synced'
        PRIVACY_REQUEST_CREATED = 'PRIVACY_REQUEST_CREATED', 'Privacy request created'
        # Phase 7 (MDM commands; BYOD devices never receive full-device actions)
        MDM_COMMAND_ISSUED = 'MDM_COMMAND_ISSUED', 'MDM command issued'
        MDM_COMMAND_FAILED = 'MDM_COMMAND_FAILED', 'MDM command failed'
        # Phase 8 (remote assist; every session needs fresh employee consent)
        REMOTE_ASSIST_REQUESTED = 'REMOTE_ASSIST_REQUESTED', 'Remote assist requested'
        REMOTE_ASSIST_CONSENTED = 'REMOTE_ASSIST_CONSENTED', 'Remote assist consented'
        REMOTE_ASSIST_STARTED = 'REMOTE_ASSIST_STARTED', 'Remote assist started'
        REMOTE_ASSIST_STOPPED = 'REMOTE_ASSIST_STOPPED', 'Remote assist stopped'
        REMOTE_ASSIST_DECLINED = 'REMOTE_ASSIST_DECLINED', 'Remote assist declined'
        REMOTE_ASSIST_EXPIRED = 'REMOTE_ASSIST_EXPIRED', 'Remote assist expired'
        REMOTE_ASSIST_FAILED = 'REMOTE_ASSIST_FAILED', 'Remote assist failed'
        # Phase 9 (explicit, audited re-enrol of an ACTIVE assignment)
        CREDENTIALS_REVOKED = 'CREDENTIALS_REVOKED', 'Device credentials revoked by re-enrol'
        RE_ENROLLED = 'RE_ENROLLED', 'Assignment reset for re-enrolment'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(DeviceAssignment, on_delete=models.PROTECT, related_name='installation_events')
    event_type = models.CharField(max_length=64, choices=EventType.choices)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.pk and InstallationEvent.objects.filter(pk=self.pk).exists():
            raise RuntimeError('InstallationEvent entries are append-only.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError('InstallationEvent entries are append-only.')

    def __str__(self):
        return f"{self.event_type} {self.assignment_id}"


class Heartbeat(models.Model):
    """Device-reported health sample. Retention is bounded by purge_old_heartbeats()."""
    class AppState(models.TextChoices):
        FOREGROUND = 'FOREGROUND', 'Foreground'
        BACKGROUND = 'BACKGROUND', 'Background'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(DeviceAssignment, on_delete=models.PROTECT, related_name='heartbeats')
    installation = models.ForeignKey('device_enrollment.DeviceInstallation', null=True, blank=True, on_delete=models.PROTECT, related_name='heartbeats')
    version_code = models.PositiveIntegerField(null=True, blank=True)
    os_version = models.CharField(max_length=32, blank=True, default='')
    device_model = models.CharField(max_length=128, blank=True, default='')
    battery_pct = models.PositiveSmallIntegerField(null=True, blank=True)
    network_type = models.CharField(max_length=32, blank=True, default='')
    app_state = models.CharField(max_length=16, choices=AppState.choices, default=AppState.FOREGROUND)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']
        indexes = [models.Index(fields=['assignment', 'recorded_at'])]

    def __str__(self):
        return f"Heartbeat {self.assignment_id} {self.recorded_at}"
