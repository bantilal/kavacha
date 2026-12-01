"""Phase 9 pilot readiness, RBAC facts and explicit audited re-enrol."""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit_logs.utils import write_audit_log
from apps.device_enrollment.models import DeviceInstallation, EnrollmentInvitation
from apps.device_enrollment.serializers import EnrollmentInvitationSerializer
from apps.devices.models import DeviceAssignment
from apps.installation_events.models import InstallationEvent
from apps.remote_assist.models import AssistEvent, AssistSession

from .services import build_readiness, build_roles


User = get_user_model()
CONFIRMATION_TEXT = 'RE-ENROL'


class CanReadPilot(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated
                    and request.user.role in ('SUPER_ADMIN', 'ORG_ADMIN', 'SUPPORT_AGENT', 'AUDITOR'))


class CanReEnrol(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'SUPER_ADMIN')


class PilotReadMixin:
    permission_classes = [CanReadPilot]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'pilot'


class PilotReadinessView(PilotReadMixin, APIView):
    def get(self, request):
        return Response(build_readiness(request.user))


class PilotRolesView(PilotReadMixin, APIView):
    def get(self, request):
        return Response(build_roles(request.user))


class ReEnrolSerializer(serializers.Serializer):
    assignment = serializers.UUIDField()
    reason = serializers.CharField(min_length=8, max_length=500, trim_whitespace=True)
    confirm = serializers.BooleanField()
    confirmation_text = serializers.CharField(max_length=32, trim_whitespace=True)

    def validate(self, attrs):
        if attrs['confirm'] is not True:
            raise serializers.ValidationError({'confirm': 'Explicit confirmation is required.'})
        if attrs['confirmation_text'] != CONFIRMATION_TEXT:
            raise serializers.ValidationError({'confirmation_text': f'Type exactly "{CONFIRMATION_TEXT}".'})
        return attrs


def client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class ReEnrolView(APIView):
    """Revoke active device credentials and issue a fresh invitation.

    SUPER_ADMIN only. This never deletes rows, never changes employment status,
    and writes audit and append-only event rows in the same transaction.
    """

    permission_classes = [CanReEnrol]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'pilot'

    def post(self, request, pk=None):
        serializer = ReEnrolSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if str(data['assignment']) != str(pk):
            return Response({'detail': 'Assignment in the URL and body must match.'}, status=status.HTTP_400_BAD_REQUEST)
        now = timezone.now()

        with transaction.atomic():
            assignment = DeviceAssignment.objects.select_for_update().filter(id=data['assignment']).first()
            if not assignment:
                return Response({'detail': 'Assignment not found.'}, status=status.HTTP_404_NOT_FOUND)
            if assignment.status == DeviceAssignment.Status.REVOKED:
                return Response({'detail': 'A revoked assignment cannot be re-enrolled; create a new assignment.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if assignment.status != DeviceAssignment.Status.ACTIVE:
                return Response({'detail': 'Only an ACTIVE assignment can be re-enrolled.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if assignment.employee.status != 'ACTIVE':
                return Response({'detail': 'Employee must be ACTIVE to re-enrol a device.'},
                                status=status.HTTP_400_BAD_REQUEST)

            installations = list(DeviceInstallation.objects.select_for_update().filter(assignment=assignment))
            revocable = [inst for inst in installations if inst.is_active or inst.is_verified]
            sessions = list(AssistSession.objects.select_for_update().filter(
                installation__in=[inst.id for inst in revocable],
                status__in=(AssistSession.Status.ACTIVE, AssistSession.Status.REQUESTED),
            ))

            for session in sessions:
                was_active = session.status == AssistSession.Status.ACTIVE
                event_type = AssistEvent.EventType.STOPPED if was_active else AssistEvent.EventType.EXPIRED
                session.status = AssistSession.Status.STOPPED if was_active else AssistSession.Status.EXPIRED
                if was_active:
                    session.stopped_at = now
                    session.stopped_by = request.user
                    session.stop_reason = 'Device credentials revoked by re-enrol'
                session.save(update_fields=['status', 'stopped_at', 'stopped_by', 'stop_reason'])
                AssistEvent.objects.create(session=session, event_type=event_type, actor=request.user,
                                           metadata={'reason': 're-enrol', 'seed': False})
                write_audit_log(actor=request.user, action='REMOTE_ASSIST_STOPPED', object_type='AssistSession',
                                object_id=session.id, metadata={'reason': 're-enrol'}, ip=client_ip(request))

            invitation_ids = []
            for invitation in EnrollmentInvitation.objects.select_for_update().filter(
                    assignment=assignment, revoked_at__isnull=True, redeemed_at__isnull=True):
                invitation.revoked_at = now
                invitation.save(update_fields=['revoked_at', 'updated_at'])
                invitation_ids.append(str(invitation.id))
                write_audit_log(actor=request.user, action='RE_ENROL_INVITATION_REVOKED',
                                object_type='EnrollmentInvitation', object_id=invitation.id,
                                metadata={'reason': data['reason']}, ip=client_ip(request))

            installation_ids = []
            for installation in revocable:
                installation.is_active = False
                installation.is_verified = False
                installation.push_token = None
                installation.save(update_fields=['is_active', 'is_verified', 'push_token', 'updated_at'])
                installation_ids.append(str(installation.id))
                write_audit_log(actor=request.user, action='RE_ENROL_CREDENTIALS_REVOKED',
                                object_type='DeviceInstallation', object_id=installation.id,
                                metadata={'reason': data['reason'], 'assignment': str(assignment.id)},
                                ip=client_ip(request))

            previous_status = assignment.status
            assignment.status = DeviceAssignment.Status.PENDING
            assignment.requires_admin_approval = True
            assignment.is_offline = False
            assignment.offline_since = None
            assignment.save(update_fields=['status', 'requires_admin_approval', 'is_offline', 'offline_since', 'updated_at'])

            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
            invitation = EnrollmentInvitation.objects.create(
                assignment=assignment, token_hash=token_hash, token_tail=raw_token[-8:],
                expires_at=now + timedelta(hours=72), created_by=request.user,
            )

            InstallationEvent.objects.create(
                assignment=assignment, event_type=InstallationEvent.EventType.CREDENTIALS_REVOKED,
                metadata={'reason': data['reason'], 'installations': len(installation_ids),
                          'invitations': len(invitation_ids), 'sessions': len(sessions)},
            )
            InstallationEvent.objects.create(
                assignment=assignment, event_type=InstallationEvent.EventType.RE_ENROLLED,
                metadata={'from_status': previous_status, 'reason': data['reason'], 'seed': False},
            )
            write_audit_log(actor=request.user, action='RE_ENROL_COMPLETED', object_type='DeviceAssignment',
                            object_id=assignment.id,
                            metadata={'reason': data['reason'], 'from_status': previous_status,
                                      'revoked_installations': installation_ids,
                                      'revoked_invitations': invitation_ids, 'new_invitation': str(invitation.id)},
                            ip=client_ip(request))

        result = EnrollmentInvitationSerializer(invitation).data
        result.update({
            'raw_token_once': raw_token,
            'invite_url': f"{settings.FRONTEND_BASE_URL.rstrip('/')}/enroll?token={raw_token}",
            'warning': 'This link/token is shown once. Only its hash is stored. Store it securely before leaving this page.',
            'summary': {
                'assignment_status': DeviceAssignment.Status.PENDING,
                'revoked_installations': len(installation_ids),
                'revoked_invitations': len(invitation_ids),
                'stopped_sessions': len(sessions),
            },
        })
        return Response(result, status=status.HTTP_200_OK)
