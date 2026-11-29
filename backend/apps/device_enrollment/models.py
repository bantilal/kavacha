import uuid
from django.conf import settings
from django.db import models
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee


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


class DeviceInstallation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(DeviceAssignment, on_delete=models.PROTECT, related_name='installations')
    public_key = models.TextField()
    key_fingerprint = models.CharField(max_length=64, unique=True)
    installed_version_code = models.PositiveIntegerField(null=True, blank=True)
    app_package = models.CharField(max_length=255)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=False)
    first_launch_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    push_token = models.CharField(max_length=512, null=True, blank=True)  # FCM token; never logged
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Installation {self.assignment_id} {self.key_fingerprint[:12]}"


class OtpChallenge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    installation = models.ForeignKey(DeviceInstallation, null=True, blank=True, on_delete=models.PROTECT, related_name='otp_challenges')
    invitation = models.ForeignKey(EnrollmentInvitation, null=True, blank=True, on_delete=models.PROTECT, related_name='otp_challenges')
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    consumed_at = models.DateTimeField(null=True, blank=True)
    resend_available_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class EnrollmentChallenge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    installation = models.ForeignKey(DeviceInstallation, on_delete=models.PROTECT, related_name='enrollment_challenges')
    nonce = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class ConsentRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='consent_records')
    assignment = models.ForeignKey(DeviceAssignment, on_delete=models.PROTECT, related_name='consent_records')
    policy_version = models.CharField(max_length=50)
    scope = models.JSONField(default=list, blank=True)
    accepted_at = models.DateTimeField(auto_now_add=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-accepted_at']
