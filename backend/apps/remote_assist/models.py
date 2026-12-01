import uuid

from django.conf import settings
from django.db import models


class AssistSession(models.Model):
    """One explicitly consented remote-assist session. Never records or captures media."""

    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Awaiting employee consent'
        DECLINED = 'DECLINED', 'Declined by employee'
        ACTIVE = 'ACTIVE', 'Active'
        STOPPED = 'STOPPED', 'Stopped'
        EXPIRED = 'EXPIRED', 'Expired'
        FAILED = 'FAILED', 'Provider failed'

    class Mode(models.TextChoices):
        VIEW_ONLY = 'VIEW_ONLY', 'View only'
        CONTROL = 'CONTROL', 'Remote control (accessibility consent required)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    installation = models.ForeignKey('device_enrollment.DeviceInstallation', on_delete=models.PROTECT, related_name='assist_sessions')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='requested_assist_sessions')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)
    requested_mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.VIEW_ONLY)
    active_mode = models.CharField(max_length=10, choices=Mode.choices, blank=True, default='')
    reason = models.CharField(max_length=500)
    duration_minutes = models.PositiveSmallIntegerField(default=15)
    consent_at = models.DateTimeField(null=True, blank=True)
    consent_version = models.CharField(max_length=50, blank=True, default='')
    accessibility_consent = models.BooleanField(default=False)
    provider = models.CharField(max_length=40, blank=True, default='')
    provider_room = models.CharField(max_length=120, blank=True, default='')
    provider_detail = models.TextField(blank=True, default='')
    started_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    stop_reason = models.CharField(max_length=300, blank=True, default='')
    stopped_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='stopped_assist_sessions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def recording_enabled(self):
        """Always False. There is no recording setting, provider flag or capture path."""
        return False

    def __str__(self):
        return f'{self.status} {self.active_mode or self.requested_mode} {self.installation_id}'


class AssistEvent(models.Model):
    class EventType(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Requested'
        DECLINED = 'DECLINED', 'Declined'
        CONSENTED = 'CONSENTED', 'Consented'
        STARTED = 'STARTED', 'Started'
        STOPPED = 'STOPPED', 'Stopped'
        EXPIRED = 'EXPIRED', 'Expired'
        FAILED = 'FAILED', 'Provider failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(AssistSession, on_delete=models.PROTECT, related_name='events')
    event_type = models.CharField(max_length=12, choices=EventType.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='assist_events')
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.pk and AssistEvent.objects.filter(pk=self.pk).exists():
            raise RuntimeError('AssistEvent entries are append-only.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError('AssistEvent entries are append-only.')

    def __str__(self):
        return f'{self.event_type} {self.session_id}'
