from pathlib import Path
import os
from django.db import transaction
from django.utils import timezone
from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.http import require_GET
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from apps.accounts.permissions import IsReadOnlyStaff, IsAdminRole
from apps.audit_logs.utils import write_audit_log
from .models import AppRelease
from .serializers import AppReleaseSerializer, AppReleaseUploadSerializer
from .storage import get_storage, verify_signature, StorageError
from .validation import validate_apk, ApkValidationError


def ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    return xff.split(',')[0].strip() if xff else request.META.get('REMOTE_ADDR')


class AppReleaseViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AppRelease.objects.select_related('published_by','created_by').all()
    serializer_class = AppReleaseSerializer
    permission_classes = [IsReadOnlyStaff]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['version_name','package_name','channel','status']
    ordering_fields = ['created_at','version_code','published_at','channel']

    def get_queryset(self):
        qs = super().get_queryset()
        channel = self.request.query_params.get('channel')
        status_q = self.request.query_params.get('status')
        if channel: qs = qs.filter(channel=channel)
        if status_q: qs = qs.filter(status=status_q)
        return qs

    def create(self, request, *args, **kwargs):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        ser = AppReleaseUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        f = ser.validated_data['file']
        channel = ser.validated_data['channel']
        expected_pkg = getattr(settings, 'APP_PACKAGE_ID', 'com.trackingsystem.kavach')
        try:
            meta = validate_apk(f, expected_package=expected_pkg)
        except ApkValidationError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        if meta.get('version_code') is None or not meta.get('package_name'):
            return Response({'detail': 'Could not read package name/versionCode from APK.'}, status=status.HTTP_400_BAD_REQUEST)
        # version must be higher than latest of channel
        latest = AppRelease.objects.filter(package_name=meta['package_name'], platform=AppRelease.Platform.ANDROID, channel=channel).order_by('-version_code').first()
        if latest and meta['version_code'] <= latest.version_code:
            return Response({'detail': f'versionCode must be higher than latest in {channel} ({latest.version_code}).'}, status=status.HTTP_400_BAD_REQUEST)
        if AppRelease.objects.filter(package_name=meta['package_name'], platform=AppRelease.Platform.ANDROID, channel=channel, version_code=meta['version_code']).exists():
            return Response({'detail': 'Duplicate version_code for this package/platform/channel.'}, status=status.HTTP_400_BAD_REQUEST)

        version_name = ser.validated_data.get('version_name') or meta.get('version_name') or str(meta['version_code'])
        storage_key = f"releases/{channel}/android/{meta['package_name']}/{meta['version_code']}/host-app.apk"
        storage = get_storage()
        try:
            f.seek(0)
            storage.save(storage_key, f)
        except StorageError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            rel = AppRelease.objects.create(
                version_name=version_name,
                version_code=meta['version_code'],
                package_name=meta['package_name'],
                platform=AppRelease.Platform.ANDROID,
                channel=channel,
                storage_key=storage_key,
                sha256=meta['sha256'],
                file_size=meta['file_size'],
                signing_cert_sha256=meta.get('signing_cert_sha256',''),
                release_notes=ser.validated_data.get('release_notes',''),
                is_mandatory=ser.validated_data.get('is_mandatory', False),
                minimum_supported_version=ser.validated_data.get('minimum_supported_version'),
                status=AppRelease.Status.DRAFT,
                created_by=request.user,
            )
            write_audit_log(actor=request.user, action='RELEASE_UPLOADED', object_type='AppRelease', object_id=rel.id, metadata={'version_code':rel.version_code,'channel':rel.channel,'sha256':rel.sha256}, ip=ip(request))
        return Response(AppReleaseSerializer(rel).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def publish(self, request, pk=None):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        rel = self.get_object()
        with transaction.atomic():
            AppRelease.objects.select_for_update().filter(package_name=rel.package_name, platform=rel.platform, channel=rel.channel, status=AppRelease.Status.PUBLISHED).exclude(id=rel.id).update(status=AppRelease.Status.ROLLED_BACK, updated_at=timezone.now())
            rel.status = AppRelease.Status.PUBLISHED
            rel.published_at = timezone.now()
            rel.published_by = request.user
            rel.save(update_fields=['status','published_at','published_by','updated_at'])
            write_audit_log(actor=request.user, action='RELEASE_PUBLISHED', object_type='AppRelease', object_id=rel.id, metadata={'version_code':rel.version_code,'channel':rel.channel}, ip=ip(request))
        return Response(AppReleaseSerializer(rel).data)

    @action(detail=True, methods=['post'])
    def rollback(self, request, pk=None):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        rel = self.get_object()
        with transaction.atomic():
            rel.status = AppRelease.Status.ROLLED_BACK
            rel.save(update_fields=['status','updated_at'])
            write_audit_log(actor=request.user, action='RELEASE_ROLLED_BACK', object_type='AppRelease', object_id=rel.id, metadata={'version_code':rel.version_code,'channel':rel.channel}, ip=ip(request))
        return Response(AppReleaseSerializer(rel).data)

    @action(detail=True, methods=['post'])
    def update_policy(self, request, pk=None):
        """Audited mandatory/minimum-version toggle for a release (Phase 6)."""
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail': 'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        rel = self.get_object()
        mandatory = request.data.get('is_mandatory', rel.is_mandatory)
        if not isinstance(mandatory, bool):
            return Response({'detail': 'is_mandatory must be a boolean.'}, status=status.HTTP_400_BAD_REQUEST)
        minimum = request.data.get('minimum_supported_version', rel.minimum_supported_version)
        if minimum not in (None, ''):
            try:
                minimum = int(minimum)
                if minimum < 0:
                    raise ValueError
            except (TypeError, ValueError):
                return Response({'detail': 'minimum_supported_version must be a non-negative integer.'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            minimum = None
        with transaction.atomic():
            rel.is_mandatory = mandatory
            rel.minimum_supported_version = minimum
            rel.save(update_fields=['is_mandatory', 'minimum_supported_version', 'updated_at'])
            write_audit_log(actor=request.user, action='RELEASE_UPDATE_POLICY_CHANGED', object_type='AppRelease',
                            object_id=rel.id, metadata={'version_code': rel.version_code, 'is_mandatory': mandatory,
                                                        'minimum_supported_version': minimum}, ip=ip(request))
        return Response(AppReleaseSerializer(rel).data)


@never_cache
@require_GET
def signed_download_view(request):
    key = request.GET.get('key','')
    expires = request.GET.get('expires','')
    sig = request.GET.get('sig','')
    if not key or not verify_signature(key, expires, sig):
        raise Http404()
    storage = get_storage()
    if not storage.exists(key):
        raise Http404()
    resp = FileResponse(storage.open(key,'rb'), as_attachment=True, filename=Path(key).name)
    resp['Cache-Control'] = 'no-store'
    resp['Referrer-Policy'] = 'no-referrer'
    return resp
