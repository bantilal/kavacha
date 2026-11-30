"""Phase 5 device and admin endpoints for work-scope monitoring and privacy."""
from datetime import date, datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsReadOnlyStaff
from apps.audit_logs.utils import write_audit_log
from apps.device_enrollment.device_auth import DeviceJWTAuthentication
from apps.device_enrollment.device_views import InstallationRateThrottle
from apps.device_enrollment.models import DeviceInstallation
from apps.devices.models import DeviceAssignment
from apps.installation_events.models import Heartbeat, InstallationEvent

from .models import ApprovedWorkApp, DataRequest, ForegroundUsage
from .services import (
    approved_apps_payload, delete_monitoring_data, export_payload, get_state,
    monitoring_allowed, pause_monitoring, resume_monitoring, sync_usage,
)

ET = InstallationEvent.EventType


class DeviceMonitoringBase(APIView):
    authentication_classes = [DeviceJWTAuthentication]
    throttle_classes = [InstallationRateThrottle]

    def _too_large(self, request):
        return len(request.body) > int(getattr(settings, 'DEVICE_EVENT_MAX_BYTES', 8192))


class MonitoringConfigView(DeviceMonitoringBase):
    """GET /api/v1/devices/monitoring/config/ - allow-list and consent/pause state only."""

    def get(self, request):
        installation = request.user.installation
        allowed, reason, state = monitoring_allowed(installation)
        return Response({
            'monitoring_enabled': allowed,
            'reason': reason,
            'ownership_type': installation.assignment.ownership_type,
            'assignment_status': installation.assignment.status,
            'consent_active': state.consent_active,
            'consent_policy_version': state.consent_version,
            'privacy_notice_version': getattr(settings, 'MONITORING_NOTICE_VERSION', '1.0'),
            'paused': state.paused,
            'pause_until': state.pause_until,
            'pause_reason': state.pause_reason,
            'can_pause': installation.assignment.ownership_type == DeviceAssignment.OwnershipType.BYOD,
            'collection': ['device_status', 'app_version', 'battery', 'network_type', 'approved_work_app_foreground_time'],
            'forbidden': ['message_content', 'personal_app_usage', 'photos', 'contacts', 'keystrokes', 'location_history', 'passwords'],
            'retention_days': int(getattr(settings, 'MONITORING_RETENTION_DAYS', 90)),
            'approved_apps': approved_apps_payload() if allowed else [],
            'server_time': timezone.now(),
        })


class MonitoringPauseView(DeviceMonitoringBase):
    """POST /api/v1/devices/monitoring/pause/ - employee-controlled pause on BYOD only."""

    def post(self, request):
        installation = request.user.installation
        if installation.assignment.ownership_type != DeviceAssignment.OwnershipType.BYOD:
            return Response({'detail': 'Pause is available only on BYOD devices.'}, status=status.HTTP_403_FORBIDDEN)
        paused = request.data.get('paused')
        if not isinstance(paused, bool):
            return Response({'detail': 'paused must be a boolean.'}, status=status.HTTP_400_BAD_REQUEST)
        if paused:
            try:
                minutes = int(request.data.get('duration_minutes', 60))
            except (TypeError, ValueError):
                return Response({'detail': 'duration_minutes must be an integer.'}, status=status.HTTP_400_BAD_REQUEST)
            if minutes < 1 or minutes > 1440:
                return Response({'detail': 'duration_minutes must be between 1 and 1440.'}, status=status.HTTP_400_BAD_REQUEST)
            state = pause_monitoring(installation, request.data.get('reason', ''), minutes)
            action = 'MONITORING_PAUSED_BY_EMPLOYEE'
        else:
            state = resume_monitoring(installation)
            action = 'MONITORING_RESUMED_BY_EMPLOYEE'
        write_audit_log(actor=None, action=action, object_type='DeviceInstallation', object_id=installation.id,
                        metadata={'assignment_id': str(installation.assignment.id), 'paused': state.paused,
                                  'pause_until': state.pause_until.isoformat() if state.pause_until else None,
                                  'reason': state.pause_reason})
        return Response({'paused': state.paused, 'pause_until': state.pause_until,
                         'reason': state.pause_reason, 'monitoring_enabled': monitoring_allowed(installation)[0]})


class WorkUsageView(DeviceMonitoringBase):
    """POST /api/v1/devices/monitoring/usage/ - only approved work apps, daily totals."""

    def post(self, request):
        if self._too_large(request):
            return Response({'detail': 'Payload too large.'}, status=status.HTTP_400_BAD_REQUEST)
        allowed, reason, _ = monitoring_allowed(request.user.installation)
        if not allowed:
            return Response({'status': 'SKIPPED', 'reason': reason}, status=status.HTTP_202_ACCEPTED)
        raw_date = request.data.get('date')
        apps = request.data.get('apps')
        try:
            usage_date = date.fromisoformat(str(raw_date))
        except (TypeError, ValueError):
            return Response({'detail': 'date must be YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
        today = timezone.localdate()
        if usage_date > today or usage_date < today - timedelta(days=int(getattr(settings, 'WORK_USAGE_MAX_DAYS_OLD', 30))):
            return Response({'detail': 'date is outside the allowed window.'}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(apps, list) or len(apps) > int(getattr(settings, 'WORK_USAGE_MAX_APPS', 50)):
            return Response({'detail': 'apps must be a list within the configured limit.'}, status=status.HTTP_400_BAD_REQUEST)
        for item in apps:
            if not isinstance(item, dict) or not isinstance(item.get('package_name'), str) or len(item['package_name']) > 255:
                return Response({'detail': 'Invalid app entry.'}, status=status.HTTP_400_BAD_REQUEST)
        stored, skipped = sync_usage(request.user.installation, usage_date, apps)
        return Response({'status': 'RECORDED', 'date': usage_date.isoformat(), 'stored': stored, 'skipped': skipped})


class DevicePrivacyRequestView(DeviceMonitoringBase):
    """GET/POST /api/v1/devices/privacy/requests/ - employee export/erasure requests."""

    def get(self, request):
        rows = DataRequest.objects.filter(installation=request.user.installation).values(
            'id', 'request_type', 'status', 'reason', 'created_at', 'resolved_at')
        return Response({'results': list(rows)})

    def post(self, request):
        if self._too_large(request):
            return Response({'detail': 'Payload too large.'}, status=status.HTTP_400_BAD_REQUEST)
        request_type = request.data.get('request_type')
        if request_type not in (DataRequest.RequestType.EXPORT, DataRequest.RequestType.DELETE):
            return Response({'detail': 'request_type must be EXPORT or DELETE.'}, status=status.HTTP_400_BAD_REQUEST)
        installation = request.user.installation
        with transaction.atomic():
            obj = DataRequest.objects.create(installation=installation, request_type=request_type,
                                             reason=str(request.data.get('reason', ''))[:500])
            InstallationEvent.objects.create(assignment=installation.assignment, event_type=ET.PRIVACY_REQUEST_CREATED, metadata={
                'installation_id': str(installation.id), 'request_type': request_type, 'request_id': str(obj.id),
            })
            write_audit_log(actor=None, action='PRIVACY_REQUEST_CREATED', object_type='DataRequest', object_id=obj.id,
                            metadata={'request_type': request_type, 'assignment_id': str(installation.assignment.id)})
        return Response({'id': str(obj.id), 'request_type': obj.request_type, 'status': obj.status,
                         'created_at': obj.created_at}, status=status.HTTP_201_CREATED)


class AdminMonitoringSummaryView(APIView):
    """GET /api/v1/admin/monitoring/summary/ - real, non-sensitive work-scope data."""

    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        rows = []
        today = timezone.localdate()
        installations = DeviceInstallation.objects.select_related('assignment', 'assignment__employee').order_by('-created_at')
        for inst in installations:
            state = get_state(inst)
            heartbeat = Heartbeat.objects.filter(installation=inst).order_by('-recorded_at').first()
            usage_rows = ForegroundUsage.objects.filter(installation=inst, usage_date=today).select_related('approved_app')
            rows.append({
                'installation_id': str(inst.id),
                'employee': inst.assignment.employee.full_name,
                'employee_code': inst.assignment.employee.employee_code,
                'device_label': inst.assignment.device_label,
                'ownership_type': inst.assignment.ownership_type,
                'assignment_status': inst.assignment.status,
                'consent_active': bool(state and state.consent_active),
                'consent_policy_version': state.consent_version if state else '',
                'paused': bool(state and state.paused),
                'pause_until': state.pause_until if state else None,
                'last_heartbeat_at': heartbeat.recorded_at if heartbeat else None,
                'app_version_code': heartbeat.version_code if heartbeat else inst.installed_version_code,
                'device_model': heartbeat.device_model if heartbeat else '',
                'battery_pct': heartbeat.battery_pct if heartbeat else None,
                'network_type': heartbeat.network_type if heartbeat else '',
                'app_state': heartbeat.app_state if heartbeat else '',
                'foreground_today_seconds': sum(u.foreground_seconds for u in usage_rows),
                'approved_apps_today': [{'package_name': u.approved_app.package_name, 'label': u.approved_app.label,
                                         'foreground_seconds': u.foreground_seconds} for u in usage_rows],
                'last_usage_sync_at': state.last_usage_sync_at if state else None,
            })
        return Response({'results': rows})


class AdminApprovedAppsView(APIView):
    """GET/POST /api/v1/admin/monitoring/approved-apps/ - server-side allow-list."""

    def get_permissions(self):
        return [IsAdminRole() if self.request.method != 'GET' else IsReadOnlyStaff()]

    def get(self, request):
        return Response({'results': list(ApprovedWorkApp.objects.values('id', 'package_name', 'label', 'is_active', 'updated_at'))})

    def post(self, request):
        package = str(request.data.get('package_name', '')).strip()
        label = str(request.data.get('label', '')).strip()
        if not package or not label:
            return Response({'detail': 'package_name and label are required.'}, status=status.HTTP_400_BAD_REQUEST)
        if ApprovedWorkApp.objects.filter(package_name=package).exists():
            return Response({'detail': 'This package is already approved.'}, status=status.HTTP_400_BAD_REQUEST)
        obj = ApprovedWorkApp.objects.create(package_name=package, label=label[:120],
                                             is_active=bool(request.data.get('is_active', True)), created_by=request.user)
        write_audit_log(actor=request.user, action='APPROVED_WORK_APP_CREATED', object_type='ApprovedWorkApp', object_id=obj.id,
                        metadata={'package_name': package, 'label': obj.label})
        return Response({'id': str(obj.id), 'package_name': obj.package_name, 'label': obj.label, 'is_active': obj.is_active},
                        status=status.HTTP_201_CREATED)


class AdminApprovedAppDetailView(APIView):
    """PATCH/DELETE /api/v1/admin/monitoring/approved-apps/<id>/ - disable or remove allow-list entry."""

    permission_classes = [IsAdminRole]

    def _get(self, pk):
        return ApprovedWorkApp.objects.filter(pk=pk).first()

    def patch(self, request, pk):
        obj = self._get(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        active = request.data.get('is_active')
        if not isinstance(active, bool):
            return Response({'detail': 'is_active must be a boolean.'}, status=status.HTTP_400_BAD_REQUEST)
        obj.is_active = active
        obj.save(update_fields=['is_active', 'updated_at'])
        write_audit_log(actor=request.user, action='APPROVED_WORK_APP_UPDATED', object_type='ApprovedWorkApp', object_id=obj.id,
                        metadata={'is_active': active})
        return Response({'id': str(obj.id), 'package_name': obj.package_name, 'label': obj.label, 'is_active': obj.is_active})

    def delete(self, request, pk):
        obj = self._get(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        if ForegroundUsage.objects.filter(approved_app=obj).exists():
            return Response({'detail': 'Disable this app instead of deleting it; historical usage must stay intact.'},
                            status=status.HTTP_409_CONFLICT)
        write_audit_log(actor=request.user, action='APPROVED_WORK_APP_DELETED', object_type='ApprovedWorkApp', object_id=obj.id,
                        metadata={'package_name': obj.package_name})
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminDataRequestView(APIView):
    """GET /api/v1/admin/privacy/requests/ - serialized employee requests."""

    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        rows = DataRequest.objects.select_related('installation', 'installation__assignment', 'installation__assignment__employee')
        result = []
        for r in rows:
            result.append({
                'id': str(r.id), 'request_type': r.request_type, 'status': r.status, 'reason': r.reason,
                'created_at': r.created_at, 'resolved_at': r.resolved_at,
                'employee': r.installation.assignment.employee.full_name,
                'employee_code': r.installation.assignment.employee.employee_code,
                'installation_id': str(r.installation_id),
            })
        return Response({'results': result})


class AdminDataRequestActionView(APIView):
    """POST decision/complete actions; export returns JSON, delete removes only monitoring samples."""

    permission_classes = [IsAdminRole]

    def _get(self, pk):
        return DataRequest.objects.filter(pk=pk).select_related('installation').first()

    def post(self, request, pk, action):
        obj = self._get(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        note = str(request.data.get('note', ''))[:500]
        if action == 'decision':
            decision = request.data.get('decision')
            if decision not in (DataRequest.Status.APPROVED, DataRequest.Status.REJECTED):
                return Response({'detail': 'decision must be APPROVED or REJECTED.'}, status=status.HTTP_400_BAD_REQUEST)
            if obj.status != DataRequest.Status.PENDING:
                return Response({'detail': 'Only a pending request can be decided.'}, status=status.HTTP_409_CONFLICT)
            obj.status = decision
            obj.decision_note = note
            obj.resolved_at = timezone.now()
            obj.resolved_by = request.user
            obj.save(update_fields=['status', 'decision_note', 'resolved_at', 'resolved_by'])
            write_audit_log(actor=request.user, action='PRIVACY_REQUEST_DECIDED', object_type='DataRequest', object_id=obj.id,
                            metadata={'decision': decision, 'request_type': obj.request_type})
            return Response({'id': str(obj.id), 'status': obj.status, 'decision_note': obj.decision_note})
        if action == 'complete':
            if obj.status != DataRequest.Status.APPROVED:
                return Response({'detail': 'Only an approved request can be completed.'}, status=status.HTTP_409_CONFLICT)
            installation = obj.installation
            if obj.request_type == DataRequest.RequestType.EXPORT:
                payload = export_payload(installation)
                result = {'export': payload}
            else:
                result = {'deleted': delete_monitoring_data(installation)}
            with transaction.atomic():
                obj.status = DataRequest.Status.COMPLETED
                obj.resolved_at = timezone.now()
                obj.resolved_by = request.user
                obj.save(update_fields=['status', 'resolved_at', 'resolved_by'])
                write_audit_log(actor=request.user, action='PRIVACY_REQUEST_COMPLETED', object_type='DataRequest', object_id=obj.id,
                                metadata={'request_type': obj.request_type,
                                          'deleted': result.get('deleted', {}),
                                          'export_categories': list(payload['categories']) if obj.request_type == DataRequest.RequestType.EXPORT else []})
            return Response({'id': str(obj.id), 'status': obj.status, **result})
        return Response({'detail': 'Unknown action.'}, status=status.HTTP_404_NOT_FOUND)


class AdminRetentionView(APIView):
    """GET /api/v1/admin/privacy/retention/ - policy and current sample counts."""

    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        return Response({
            'monitoring_retention_days': int(getattr(settings, 'MONITORING_RETENTION_DAYS', 90)),
            'heartbeat_retention_days': int(getattr(settings, 'HEARTBEAT_RETENTION_DAYS', 90)),
            'usage_rows': ForegroundUsage.objects.count(),
            'heartbeat_rows': Heartbeat.objects.count(),
            'pending_requests': DataRequest.objects.filter(status=DataRequest.Status.PENDING).count(),
            'append_only': ['AuditLog', 'InstallationEvent', 'DataRequest decision history in AuditLog'],
            'maintenance_commands': ['manage.py prune_monitoring_data', 'manage.py prune_heartbeats'],
        })
