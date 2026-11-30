import uuid

from django.conf import settings
from django.db import models


class MdmCommand(models.Model):
    """Append-only record of an admin-issued device command."""

    class Action(models.TextChoices):
        LOCK = 'LOCK', 'Lock device'
        WIPE = 'WIPE', 'Wipe company device'
        RESET = 'RESET', 'Reset device PIN/policy'

    class Status(models.TextChoices):
        ACCEPTED = 'ACCEPTED', 'Accepted by provider'
        FAILED = 'FAILED', 'Provider failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    installation = models.ForeignKey('device_enrollment.DeviceInstallation', on_delete=models.PROTECT, related_name='mdm_commands')
    action = models.CharField(max_length=10, choices=Action.choices)
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACCEPTED)
    provider = models.CharField(max_length=40)
    provider_command_id = models.CharField(max_length=120, blank=True, default='')
    detail = models.TextField(blank=True, default='')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='mdm_commands')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.pk and MdmCommand.objects.filter(pk=self.pk).exists():
            raise RuntimeError('MdmCommand entries are append-only.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError('MdmCommand entries are append-only.')

    def __str__(self):
        return f'{self.action} {self.status} {self.installation_id}'
