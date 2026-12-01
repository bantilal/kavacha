import uuid

from django.conf import settings
from django.db import models


class ApprovedWorkApp(models.Model):
    """Server-controlled allow-list. Devices may never add packages themselves."""

    package_name = models.CharField(max_length=255, unique=True)
    label = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='approved_work_apps')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['label', 'package_name']

    def __str__(self):
        return f'{self.label} ({self.package_name})'


class MonitoringState(models.Model):
    """Consent and BYOD pause state for one installation."""

    installation = models.OneToOneField('device_enrollment.DeviceInstallation', on_delete=models.PROTECT, related_name='monitoring_state')
    consent_active = models.BooleanField(default=False)
    consent_version = models.CharField(max_length=50, blank=True, default='')
    paused = models.BooleanField(default=False)
    paused_at = models.DateTimeField(null=True, blank=True)
    pause_until = models.DateTimeField(null=True, blank=True)
    pause_reason = models.CharField(max_length=200, blank=True, default='')
    last_usage_sync_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Monitoring {self.installation_id} paused={self.paused}'


class ForegroundUsage(models.Model):
    """Daily foreground seconds for an approved work app only.

    No message content, screenshots, personal app names, locations, keystrokes or files.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    installation = models.ForeignKey('device_enrollment.DeviceInstallation', on_delete=models.PROTECT, related_name='foreground_usage')
    approved_app = models.ForeignKey(ApprovedWorkApp, on_delete=models.PROTECT, related_name='foreground_usage')
    usage_date = models.DateField()
    foreground_seconds = models.PositiveIntegerField(default=0)
    source = models.CharField(max_length=32, default='usage_stats')
    recorded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-usage_date', 'approved_app__label']
        constraints = [models.UniqueConstraint(fields=['installation', 'approved_app', 'usage_date'], name='uniq_daily_work_app_usage')]
        indexes = [models.Index(fields=['installation', 'usage_date'])]

    def __str__(self):
        return f'{self.approved_app.package_name} {self.usage_date} {self.foreground_seconds}s'


class DataRequest(models.Model):
    """Employee-initiated export/erasure request. Audit history is never deleted."""

    class RequestType(models.TextChoices):
        EXPORT = 'EXPORT', 'Export my work monitoring data'
        DELETE = 'DELETE', 'Delete my work monitoring data'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        COMPLETED = 'COMPLETED', 'Completed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    installation = models.ForeignKey('device_enrollment.DeviceInstallation', on_delete=models.PROTECT, related_name='data_requests')
    request_type = models.CharField(max_length=10, choices=RequestType.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    reason = models.CharField(max_length=500, blank=True, default='')
    decision_note = models.CharField(max_length=500, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='resolved_data_requests')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.request_type} {self.status} {self.installation_id}'
