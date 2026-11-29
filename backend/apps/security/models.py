import uuid
from django.conf import settings
from django.db import models
from apps.devices.models import DeviceAssignment


class SecurityAlert(models.Model):
    class AlertType(models.TextChoices):
        WRONG_DEVICE = 'WRONG_DEVICE', 'Wrong device'
        OTP_LOCKOUT = 'OTP_LOCKOUT', 'OTP lockout'
        INVALID_SIGNATURE = 'INVALID_SIGNATURE', 'Invalid signature'
        REPEATED_INVALID_TOKEN = 'REPEATED_INVALID_TOKEN', 'Repeated invalid token'
        ENROLLMENT_LIMIT = 'ENROLLMENT_LIMIT', 'Enrollment limit exceeded'
        # Phase 4
        INSTALL_PERMISSION_REVOKED = 'INSTALL_PERMISSION_REVOKED', 'Install permission revoked'
        VERSION_BELOW_MINIMUM = 'VERSION_BELOW_MINIMUM', 'Version below minimum'
        DEVICE_OFFLINE = 'DEVICE_OFFLINE', 'Device offline'
        EXPIRED_INVITATION_USE = 'EXPIRED_INVITATION_USE', 'Expired invitation use'

    class Severity(models.TextChoices):
        LOW = 'LOW', 'Low'
        MEDIUM = 'MEDIUM', 'Medium'
        HIGH = 'HIGH', 'High'
        CRITICAL = 'CRITICAL', 'Critical'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(DeviceAssignment, null=True, blank=True, on_delete=models.PROTECT, related_name='security_alerts')
    alert_type = models.CharField(max_length=64, choices=AlertType.choices)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.MEDIUM)
    details = models.JSONField(default=dict, blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='resolved_security_alerts')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.severity} {self.alert_type}"
