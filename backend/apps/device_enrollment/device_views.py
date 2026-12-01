"""Device-authenticated reporting endpoints (Phase 4).

Devices may report installation events and heartbeats. They can never report
'verified' or 'active': those statuses are only set by server-side enrollment.
"""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.app_releases.models import AppRelease
from apps.installation_events.models import Heartbeat, InstallationEvent
from apps.security.models import SecurityAlert
from apps.security.services import create_alert

from .device_auth import DeviceJWTAuthentication


class InstallationRateThrottle(SimpleRateThrottle):
    scope = 'device_event'

    def get_cache_key(self, request, view):
        installation_id = getattr(request.user, 'id', None)
        if not installation_id:
            return None
        return f'device-events:{installation_id}'


class HeartbeatRateThrottle(InstallationRateThrottle):
    scope = 'heartbeat'

    def get_cache_key(self, request, view):
        key = super().get_cache_key(request, view)
        return f'heartbeats:{key}' if key else None


ALLOWED_EVENTS = {
    InstallationEvent.EventType.DOWNLOAD_COMPLETED,
    InstallationEvent.EventType.INSTALL_ERROR,
    InstallationEvent.EventType.UPDATE_INSTALLED,
    InstallationEvent.EventType.APP_OPENED,
}
FORBIDDEN_REPORTS = {'VERIFIED', 'ACTIVE'}
MAX_METADATA_KEYS = {'error_code', 'message', 'version_code', 'previous_version_code'}


class DeviceReportingBase(APIView):
    authentication_classes = [DeviceJWTAuthentication]
    throttle_classes = [InstallationRateThrottle]

    def _too_large(self, request):
        return len(request.body) > int(getattr(settings, 'DEVICE_EVENT_MAX_BYTES', 8192))

    def _validate_metadata(self, metadata):
        if metadata is None:
            return {}
        if not isinstance(metadata, dict):
            return None
        cleaned = {}
        for key, value in metadata.items():
            if key not in MAX_METADATA_KEYS:
                return None
            if value is None:
                continue
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                return None
            text = str(value)
            if len(text) > 200:
                return None
            cleaned[key] = text
        return cleaned


class DeviceEventsView(DeviceReportingBase):
    """POST /api/v1/devices/events/ - device credential only, append-only events."""

    def post(self, request):
        if self._too_large(request):
            return Response({'detail': 'Payload too large.'}, status=status.HTTP_400_BAD_REQUEST)
        event_type = request.data.get('event_type')
        if event_type in FORBIDDEN_REPORTS:
            return Response({'detail': 'Devices cannot report verified or active status.'}, status=status.HTTP_400_BAD_REQUEST)
        if event_type not in ALLOWED_EVENTS:
            return Response({'detail': 'Unsupported event type.'}, status=status.HTTP_400_BAD_REQUEST)
        metadata = self._validate_metadata(request.data.get('metadata'))
        if metadata is None:
            return Response({'detail': 'Invalid metadata.'}, status=status.HTTP_400_BAD_REQUEST)

        principal = request.user
        installation = principal.installation
        assignment = installation.assignment
        now = timezone.now()
        with transaction.atomic():
            InstallationEvent.objects.create(assignment=assignment, event_type=event_type, metadata={
                **metadata,
                'installation_id': str(installation.id),
                'reported_by': 'device',
            })
            if event_type == InstallationEvent.EventType.APP_OPENED and not installation.first_launch_at:
                installation.first_launch_at = now
                installation.last_seen_at = now
                installation.save(update_fields=['first_launch_at', 'last_seen_at', 'updated_at'])
                InstallationEvent.objects.create(assignment=assignment, event_type=InstallationEvent.EventType.FIRST_LAUNCH,
                                                 metadata={'installation_id': str(installation.id), 'inferred_from': 'APP_OPENED'})
            if event_type == InstallationEvent.EventType.DOWNLOAD_COMPLETED:
                version = metadata.get('version_code')
                if version:
                    installation.installed_version_code = int(version)
                    installation.save(update_fields=['installed_version_code', 'updated_at'])
            if event_type == InstallationEvent.EventType.INSTALL_ERROR:
                code = str(metadata.get('error_code', '')).upper()
                if 'PERMISSION' in code or 'BLOCKED' in code:
                    create_alert(alert_type=SecurityAlert.AlertType.INSTALL_PERMISSION_REVOKED,
                                 severity=SecurityAlert.Severity.HIGH, assignment=assignment,
                                 details={'error_code': metadata.get('error_code', ''), 'message': metadata.get('message', '')})
        return Response({'status': 'RECORDED', 'event_type': event_type}, status=status.HTTP_201_CREATED)


class DeviceHeartbeatView(DeviceReportingBase):
    """POST /api/v1/devices/heartbeat/ - stores a heartbeat and clears offline state."""
    throttle_classes = [HeartbeatRateThrottle]

    def post(self, request):
        if self._too_large(request):
            return Response({'detail': 'Payload too large.'}, status=status.HTTP_400_BAD_REQUEST)
        data = request.data
        try:
            version_code = int(data.get('version_code', 0))
            battery_pct = int(data.get('battery_pct')) if data.get('battery_pct') is not None else None
        except (TypeError, ValueError):
            return Response({'detail': 'Invalid numeric field.'}, status=status.HTTP_400_BAD_REQUEST)
        if version_code < 0 or (battery_pct is not None and not 0 <= battery_pct <= 100):
            return Response({'detail': 'Invalid numeric field.'}, status=status.HTTP_400_BAD_REQUEST)
        os_version = str(data.get('os_version', ''))[:32]
        device_model = str(data.get('device_model', ''))[:128]
        network_type = str(data.get('network_type', ''))[:32]
        app_state = str(data.get('app_state', Heartbeat.AppState.FOREGROUND))
        if app_state not in Heartbeat.AppState.values:
            return Response({'detail': 'Invalid app_state.'}, status=status.HTTP_400_BAD_REQUEST)

        installation = request.user.installation
        assignment = installation.assignment
        now = timezone.now()
        # Phase 5: consent and BYOD pause are enforced server-side. A paused or
        # unconsented device is still seen, but no work-monitoring sample is stored.
        from apps.monitoring.services import monitoring_allowed
        allowed, reason, _ = monitoring_allowed(installation)
        if not allowed:
            with transaction.atomic():
                installation.last_seen_at = now
                installation.save(update_fields=['last_seen_at', 'updated_at'])
            return Response({'status': 'SKIPPED', 'reason': reason})
        with transaction.atomic():
            installation.last_seen_at = now
            installation.save(update_fields=['last_seen_at', 'updated_at'])
            Heartbeat.objects.create(
                assignment=assignment, installation=installation, version_code=version_code,
                os_version=os_version, device_model=device_model, battery_pct=battery_pct,
                network_type=network_type, app_state=app_state,
            )
            if assignment.is_offline:
                assignment.is_offline = False
                assignment.offline_since = None
                assignment.save(update_fields=['is_offline', 'offline_since', 'updated_at'])
            release = AppRelease.objects.filter(status=AppRelease.Status.PUBLISHED, channel=assignment.release_channel,
                                                minimum_supported_version__isnull=False).order_by('-version_code').first()
            if release and version_code < release.minimum_supported_version:
                create_alert(alert_type=SecurityAlert.AlertType.VERSION_BELOW_MINIMUM, severity=SecurityAlert.Severity.LOW,
                             assignment=assignment, details={'version_code': version_code, 'minimum': release.minimum_supported_version})
        return Response({'status': 'OK', 'server_time': now.isoformat()})


class DevicePushTokenView(DeviceReportingBase):
    """POST /api/v1/devices/push-token/ - store the FCM token (never logged)."""

    def post(self, request):
        token = request.data.get('push_token')
        if not isinstance(token, str) or not token.strip() or len(token) > 512:
            return Response({'detail': 'Invalid push token.'}, status=status.HTTP_400_BAD_REQUEST)
        installation = request.user.installation
        installation.push_token = token.strip()
        installation.save(update_fields=['push_token', 'updated_at'])
        return Response({'status': 'OK'})
