"""Phase 6 in-app update endpoints.

All device endpoints use the device JWT (never an admin token) and never expose a
download URL to an inactive device. The release metadata signature is optional.
"""
from django.conf import settings
from django.db import transaction
from django.http import HttpResponseRedirect
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsReadOnlyStaff
from apps.device_enrollment.device_auth import DeviceJWTAuthentication
from apps.device_enrollment.device_views import InstallationRateThrottle
from apps.device_enrollment.models import DeviceInstallation
from apps.devices.models import DeviceAssignment
from apps.installation_events.models import InstallationEvent

from .models import AppRelease
from .storage import get_storage
from .update_signing import sign_metadata

ET = InstallationEvent.EventType


class _DeviceUpdateBase(APIView):
    authentication_classes = [DeviceJWTAuthentication]
    throttle_classes = [InstallationRateThrottle]

    def _context(self, request):
        """Return (context, error_response). Nothing is disclosed before both checks pass."""
        installation = request.user.installation
        assignment = installation.assignment
        if assignment.status != DeviceAssignment.Status.ACTIVE:
            return None, Response({'detail': 'Device is not active.'}, status=status.HTTP_403_FORBIDDEN)

        raw_code = request.headers.get('X-App-Version-Code')
        package = (request.headers.get('X-App-Package') or '').strip()
        expected_package = getattr(settings, 'APP_PACKAGE_ID', 'com.trackingsystem.kavach')
        if package != expected_package or (installation.app_package and package != installation.app_package):
            return None, Response({'detail': 'App package mismatch.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            current_code = int(raw_code)
        except (TypeError, ValueError):
            return None, Response({'detail': 'X-App-Version-Code must be an integer.'}, status=status.HTTP_400_BAD_REQUEST)
        if current_code < 0:
            return None, Response({'detail': 'X-App-Version-Code must be non-negative.'}, status=status.HTTP_400_BAD_REQUEST)

        release = AppRelease.objects.filter(
            status=AppRelease.Status.PUBLISHED,
            package_name=expected_package,
            platform=AppRelease.Platform.ANDROID,
            channel=assignment.release_channel,
        ).order_by('-version_code').first()
        return {
            'installation': installation,
            'assignment': assignment,
            'current_code': current_code,
            'package': expected_package,
            'release': release,
        }, None


class AppUpdateCheckView(_DeviceUpdateBase):
    """GET /api/v1/app/updates/check/ - device-authenticated, uses only its own channel."""

    def get(self, request):
        ctx, error = self._context(request)
        if error:
            return error
        release = ctx['release']
        current = ctx['current_code']
        available = bool(release and release.version_code > current)
        payload = {
            'update_available': available,
            'latest_version': release.version_name if release else None,
            'latest_version_code': release.version_code if release else None,
            'mandatory': bool(release and (release.is_mandatory or
                                           (release.minimum_supported_version and current < release.minimum_supported_version))),
            'release_notes': release.release_notes if release else '',
            'file_size': release.file_size if release else None,
            'sha256': release.sha256 if release else None,
            'signing_cert_sha256': release.signing_cert_sha256 if release else '',
        }
        if available:
            metadata = {
                'version_code': release.version_code,
                'sha256': release.sha256,
                'file_size': release.file_size,
                'package_name': release.package_name,
                'channel': release.channel,
            }
            signature, signing_status = sign_metadata(metadata)
            payload.update({
                'download_url': get_storage().signed_download_url(release.storage_key, ttl=300),
                'signed_metadata': metadata,
                'metadata_signature': signature,
                'metadata_signature_status': signing_status,
            })
        else:
            payload.update({'download_url': None, 'signed_metadata': None, 'metadata_signature': None,
                            'metadata_signature_status': 'no-update'})
        return Response(payload)


class AppUpdateDownloadView(_DeviceUpdateBase):
    """Re-authorises every download, records a device event, then issues a short-lived URL.

    GET redirects (browser fallback); POST returns JSON for the native installer so the
    WebView never tries to render an APK binary. Neither path bypasses user confirmation.
    """

    def _authorise(self, request):
        ctx, error = self._context(request)
        if error:
            return None, error
        release = ctx['release']
        if not release or release.version_code <= ctx['current_code']:
            return None, Response({'detail': 'No update available.'}, status=status.HTTP_404_NOT_FOUND)
        with transaction.atomic():
            InstallationEvent.objects.create(assignment=ctx['assignment'], event_type=ET.DOWNLOAD_AUTHORIZED, metadata={
                'version_code': str(release.version_code),
                'previous_version_code': str(ctx['current_code']),
                'installation_id': str(ctx['installation'].id),
                'source': 'in_app_update',
            })
        return {'release': release, 'url': get_storage().signed_download_url(release.storage_key, ttl=300)}, None

    def get(self, request):
        data, error = self._authorise(request)
        if error:
            return error
        response = HttpResponseRedirect(data['url'])
        response['Cache-Control'] = 'no-store'
        response['Referrer-Policy'] = 'no-referrer'
        return response

    def post(self, request):
        data, error = self._authorise(request)
        if error:
            return error
        return Response({'download_url': data['url'], 'expires_in': 300,
                         'sha256': data['release'].sha256, 'version_code': data['release'].version_code})


class AdminUpdateStatusView(APIView):
    """GET /api/v1/admin/updates/status/ - per-device update status from real events."""

    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        rows = []
        installations = DeviceInstallation.objects.select_related('assignment', 'assignment__employee').all().order_by('-created_at')
        for inst in installations:
            assignment = inst.assignment
            latest = AppRelease.objects.filter(
                status=AppRelease.Status.PUBLISHED,
                package_name=inst.app_package or getattr(settings, 'APP_PACKAGE_ID', 'com.trackingsystem.kavach'),
                platform=AppRelease.Platform.ANDROID,
                channel=assignment.release_channel,
            ).order_by('-version_code').first()
            available = bool(latest and latest.version_code > (inst.installed_version_code or 0))
            events = InstallationEvent.objects.filter(assignment=assignment)
            installed_latest = bool(latest and events.filter(
                event_type=ET.UPDATE_INSTALLED, metadata__version_code=str(latest.version_code)
            ).exists())
            downloaded = events.filter(event_type=ET.DOWNLOAD_AUTHORIZED).exists()
            failed = events.filter(event_type=ET.INSTALL_ERROR).order_by('-created_at').first()
            last_installed = events.filter(event_type=ET.UPDATE_INSTALLED).order_by('-created_at').first()
            if failed and (not last_installed or failed.created_at > last_installed.created_at):
                update_status = 'Failed'
            elif installed_latest:
                update_status = 'Installed'
            elif downloaded and available:
                update_status = 'Downloaded'
            elif available:
                update_status = 'Update available'
            else:
                update_status = 'Up to date'
            rows.append({
                'installation_id': str(inst.id),
                'assignment_id': str(assignment.id),
                'employee': assignment.employee.full_name,
                'employee_code': assignment.employee.employee_code,
                'device_label': assignment.device_label,
                'channel': assignment.release_channel,
                'assignment_status': assignment.status,
                'installed_version_code': inst.installed_version_code,
                'latest_version_code': latest.version_code if latest else None,
                'latest_version_name': latest.version_name if latest else None,
                'update_available': available,
                'update_status': update_status,
                'last_error_at': failed.created_at if failed else None,
            })
        return Response({'results': rows})
