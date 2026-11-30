"""Phase 7 MDM administration. Destructive actions require explicit confirmation."""
from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsAuditorOrAdminRead, IsReadOnlyStaff
from apps.audit_logs.utils import write_audit_log
from apps.device_enrollment.models import DeviceInstallation
from apps.devices.models import DeviceAssignment
from apps.installation_events.models import InstallationEvent

from .models import MdmCommand
from .providers import ProviderUnavailable, get_provider

ET = InstallationEvent.EventType


def client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    return forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR')


def allowed_actions(installation):
    assignment = installation.assignment
    if assignment.ownership_type == DeviceAssignment.OwnershipType.BYOD:
        return [], 'BYOD personal devices never receive wipe, full-device lock or reset commands.'
    if assignment.status != DeviceAssignment.Status.ACTIVE:
        return [], f'Actions require an ACTIVE assignment (current: {assignment.status}).'
    if not installation.is_active or not installation.is_verified:
        return [], 'Installation is not active and verified.'
    return [MdmCommand.Action.LOCK, MdmCommand.Action.WIPE, MdmCommand.Action.RESET], ''


class AdminMdmDeviceListView(APIView):
    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        provider = get_provider()
        description = provider.describe()
        rows = []
        installations = DeviceInstallation.objects.select_related('assignment', 'assignment__employee')
        for inst in installations:
            actions, blocked = allowed_actions(inst)
            try:
                state = provider.get_device_state(inst)
            except ProviderUnavailable as exc:
                state = {'managed': False, 'compliance': 'PROVIDER_UNAVAILABLE', 'note': str(exc)}
            rows.append({
                'installation_id': str(inst.id),
                'assignment_id': str(inst.assignment_id),
                'employee': inst.assignment.employee.full_name,
                'employee_code': inst.assignment.employee.employee_code,
                'device_label': inst.assignment.device_label,
                'ownership_type': inst.assignment.ownership_type,
                'assignment_status': inst.assignment.status,
                'installed_version_code': inst.installed_version_code,
                'last_seen_at': inst.last_seen_at,
                'managed': state['managed'],
                'compliance': state['compliance'],
                'provider_note': state['note'],
                'available_actions': actions,
                'blocked_reason': blocked,
            })
        return Response({'provider': description, 'results': rows})


class AdminMdmCommandView(APIView):
    """POST /api/v1/admin/mdm/devices/<installation_id>/commands/"""

    permission_classes = [IsAdminRole]

    def post(self, request, installation_id):
        installation = DeviceInstallation.objects.select_related('assignment', 'assignment__employee').filter(id=installation_id).first()
        if not installation:
            return Response({'detail': 'Installation not found.'}, status=status.HTTP_404_NOT_FOUND)
        action = request.data.get('action')
        if action not in MdmCommand.Action.values:
            return Response({'detail': 'action must be LOCK, WIPE or RESET.'}, status=status.HTTP_400_BAD_REQUEST)
        allowed, blocked = allowed_actions(installation)
        if action not in allowed:
            return Response({'detail': blocked or 'This command is not allowed for this device.'}, status=status.HTTP_403_FORBIDDEN)
        if request.data.get('confirm') is not True:
            return Response({'detail': 'Explicit confirmation is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if str(request.data.get('confirmation_text', '')).strip() != action:
            return Response({'detail': f'Type {action} exactly to confirm.'}, status=status.HTTP_400_BAD_REQUEST)
        reason = str(request.data.get('reason', '')).strip()
        if len(reason) < 8 or len(reason) > 500:
            return Response({'detail': 'A reason of at least 8 characters is required.'}, status=status.HTTP_400_BAD_REQUEST)

        provider = get_provider()
        try:
            result = provider.issue_command(installation=installation, action=action, reason=reason,
                                            requested_by=request.user)
        except ProviderUnavailable as exc:
            with transaction.atomic():
                write_audit_log(actor=request.user, action='MDM_COMMAND_FAILED', object_type='DeviceInstallation',
                                object_id=installation.id, metadata={'action': action, 'reason': reason}, ip=client_ip(request))
                InstallationEvent.objects.create(assignment=installation.assignment, event_type=ET.MDM_COMMAND_FAILED,
                                                 metadata={'action': action, 'reason': reason})
            return Response({'detail': str(exc), 'status': 'FAILED'}, status=status.HTTP_502_BAD_GATEWAY)

        command_status = MdmCommand.Status.ACCEPTED if result.get('status') == 'ACCEPTED' else MdmCommand.Status.FAILED
        with transaction.atomic():
            command = MdmCommand.objects.create(
                installation=installation, action=action, reason=reason, status=command_status,
                provider=provider.name, provider_command_id=str(result.get('provider_command_id', '')),
                detail=str(result.get('detail', ''))[:2000], requested_by=request.user,
            )
            write_audit_log(actor=request.user, action='MDM_COMMAND_ISSUED', object_type='MdmCommand', object_id=command.id,
                            metadata={'action': action, 'reason': reason, 'provider': provider.name,
                                      'installation_id': str(installation.id), 'status': command_status}, ip=client_ip(request))
            InstallationEvent.objects.create(assignment=installation.assignment, event_type=ET.MDM_COMMAND_ISSUED,
                                             metadata={'action': action, 'command_id': str(command.id), 'provider': provider.name})
        return Response({'id': str(command.id), 'action': command.action, 'status': command.status,
                         'provider': command.provider, 'provider_command_id': command.provider_command_id,
                         'detail': command.detail, 'created_at': command.created_at},
                        status=status.HTTP_201_CREATED)


class AdminMdmCommandListView(APIView):
    permission_classes = [IsAuditorOrAdminRead]

    def get(self, request):
        rows = []
        for c in MdmCommand.objects.select_related('installation', 'requested_by'):
            rows.append({
                'id': str(c.id), 'action': c.action, 'status': c.status, 'reason': c.reason,
                'provider': c.provider, 'provider_command_id': c.provider_command_id,
                'requested_by': c.requested_by.email if c.requested_by else '',
                'installation_id': str(c.installation_id), 'created_at': c.created_at,
            })
        return Response({'provider': get_provider().describe(), 'results': rows})
