import uuid
from django.db import models
from apps.devices.models import DeviceAssignment
from apps.app_releases.models import AppRelease


class AppDistribution(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        AUTHORIZED = 'AUTHORIZED', 'Authorized'
        DOWNLOADED = 'DOWNLOADED', 'Downloaded'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(DeviceAssignment, on_delete=models.PROTECT, related_name='distributions')
    release = models.ForeignKey(AppRelease, on_delete=models.PROTECT, related_name='distributions')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    authorized_count = models.PositiveIntegerField(default=0)
    download_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'release'], name='uniq_distribution_assignment_release'),
        ]
