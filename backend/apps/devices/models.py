import uuid
from django.conf import settings
from django.db import models
from apps.employees.models import Employee


class DeviceAssignment(models.Model):
    class OwnershipType(models.TextChoices):
        COMPANY = 'COMPANY', 'Company'
        BYOD = 'BYOD', 'BYOD'

    class ReleaseChannel(models.TextChoices):
        DEVELOPMENT = 'development', 'Development'
        STAGING = 'staging', 'Staging'
        PRODUCTION = 'production', 'Production'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        ENROLLMENT_PENDING = 'ENROLLMENT_PENDING', 'Enrollment Pending'
        ACTIVE = 'ACTIVE', 'Active'
        SUSPENDED = 'SUSPENDED', 'Suspended'
        REVOKED = 'REVOKED', 'Revoked'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='device_assignments')
    ownership_type = models.CharField(max_length=20, choices=OwnershipType.choices)
    device_label = models.CharField(max_length=255)
    release_channel = models.CharField(max_length=20, choices=ReleaseChannel.choices, default=ReleaseChannel.PRODUCTION)
    min_app_version = models.CharField(max_length=50, blank=True, default='')
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING)
    requires_admin_approval = models.BooleanField(default=False)
    allow_multiple_devices = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_device_assignments')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.device_label} ({self.employee.employee_code})"
