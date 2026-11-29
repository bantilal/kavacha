from rest_framework import serializers
from .models import AppRelease


class AppReleaseSerializer(serializers.ModelSerializer):
    published_by_email = serializers.CharField(source='published_by.email', read_only=True, default=None)
    created_by_email = serializers.CharField(source='created_by.email', read_only=True, default=None)

    class Meta:
        model = AppRelease
        fields = ['id','version_name','version_code','package_name','platform','channel','storage_key','sha256','file_size','signing_cert_sha256','release_notes','is_mandatory','minimum_supported_version','status','published_at','published_by','published_by_email','created_by','created_by_email','created_at','updated_at']
        read_only_fields = ['id','storage_key','sha256','file_size','signing_cert_sha256','status','published_at','published_by','published_by_email','created_by','created_by_email','created_at','updated_at']


class AppReleaseUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    channel = serializers.ChoiceField(choices=AppRelease.Channel.choices)
    version_name = serializers.CharField(max_length=50, required=False, allow_blank=True)
    release_notes = serializers.CharField(required=False, allow_blank=True, default='')
    is_mandatory = serializers.BooleanField(required=False, default=False)
    minimum_supported_version = serializers.IntegerField(required=False, allow_null=True)
