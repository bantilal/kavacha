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
