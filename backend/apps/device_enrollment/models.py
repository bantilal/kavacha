import uuid
from django.conf import settings
from django.db import models
from apps.devices.models import DeviceAssignment


class EnrollmentInvitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(DeviceAssignment, on_delete=models.PROTECT, related_name='enrollment_invitations')
    token_hash = models.CharField(max_length=64, unique=True)
    token_tail = models.CharField(max_length=8, blank=True, default='')
    expires_at = models.DateTimeField()
    redeemed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_invitations')
    download_count = models.PositiveIntegerField(default=0)
    link_opened_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def status(self):
        from django.utils import timezone
        if self.revoked_at:
            return 'REVOKED'
        if self.redeemed_at:
            return 'USED'
        if self.expires_at <= timezone.now():
            return 'EXPIRED'
        return 'ACTIVE'

    def __str__(self):
        return f"Invitation {self.assignment_id} {self.status}"
