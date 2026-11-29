import uuid
from django.conf import settings
from django.db import models


class AppRelease(models.Model):
    class Platform(models.TextChoices):
        ANDROID = 'android', 'Android'

    class Channel(models.TextChoices):
        DEVELOPMENT = 'development', 'Development'
        STAGING = 'staging', 'Staging'
        PRODUCTION = 'production', 'Production'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PUBLISHED = 'PUBLISHED', 'Published'
        ROLLED_BACK = 'ROLLED_BACK', 'Rolled back'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version_name = models.CharField(max_length=50)
    version_code = models.PositiveIntegerField()
    package_name = models.CharField(max_length=255)
    platform = models.CharField(max_length=20, choices=Platform.choices, default=Platform.ANDROID)
    channel = models.CharField(max_length=20, choices=Channel.choices)
    storage_key = models.CharField(max_length=500)
    sha256 = models.CharField(max_length=64)
    file_size = models.PositiveBigIntegerField()
    signing_cert_sha256 = models.CharField(max_length=64, blank=True, default='')
    release_notes = models.TextField(blank=True, default='')
    is_mandatory = models.BooleanField(default=False)
    minimum_supported_version = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='published_releases')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_releases')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['package_name', 'platform', 'channel', 'version_code'], name='uniq_release_pkg_platform_channel_version'),
        ]

    def __str__(self):
        return f"{self.package_name} {self.version_name} ({self.version_code}) {self.channel} {self.status}"
