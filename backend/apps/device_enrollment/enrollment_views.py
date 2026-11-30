import hashlib
from django.conf import settings
from django.utils import timezone
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes, throttle_classes, authentication_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import AnonRateThrottle
from apps.devices.models import DeviceAssignment
from apps.app_releases.models import AppRelease
from apps.installation_events.models import Heartbeat, InstallationEvent
from apps.audit_logs.utils import write_audit_log
from apps.security.models import SecurityAlert
from .models import EnrollmentInvitation, DeviceInstallation, ConsentRecord
from .services import get_valid_invitation, get_claimable_invitation, create_installation, send_otp, verify_otp, create_challenge, complete_enrollment, ip_of, verify_signature_pem
from .device_auth import issue_device_tokens, DeviceJWTAuthentication
from .models import EnrollmentChallenge


class EnrollThrottle(AnonRateThrottle):
    scope = 'enrollment'


GENERIC = {'detail': 'Enrollment request could not be processed.'}


def _inv(raw):
    inv = get_valid_invitation(raw)
    return inv


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EnrollThrottle])
def enrollment_start(request):
    token = request.data.get('token','')
    inv = _inv(token)
    if not inv:
        return Response(GENERIC, status=404)
    app_package = request.data.get('app_package','')
    version_code = request.data.get('version_code')
    public_key = request.data.get('public_key','')
    if not public_key or not app_package:
        return Response(GENERIC, status=400)
    try:
        inst = create_installation(inv, app_package, int(version_code) if version_code is not None else None, public_key, request)
    except Exception:
        return Response(GENERIC, status=400)
    return Response({'installation_id': str(inst.id), 'status': 'ENROLLMENT_PENDING'})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EnrollThrottle])
def enrollment_otp_send(request):
    token = request.data.get('token','')
    installation_id = request.data.get('installation_id')
    inv = _inv(token)
    if not inv or not installation_id:
        return Response(GENERIC, status=404)
    inst = DeviceInstallation.objects.filter(id=installation_id, assignment=inv.assignment).first()
    if not inst:
        return Response(GENERIC, status=404)
    ok, wait, dev_otp = send_otp(inv, inst, request)
    if not ok:
        return Response({'detail':'Please wait before requesting another OTP.', 'retry_after_seconds': wait}, status=429)
    resp = {'status': 'OTP_SENT'}
    if dev_otp is not None:
        resp['dev_mode'] = True
        resp['dev_otp'] = dev_otp
    return Response(resp)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EnrollThrottle])
def enrollment_otp_verify(request):
    token = request.data.get('token','')
    installation_id = request.data.get('installation_id')
    code = str(request.data.get('code','')).strip()
    inv = _inv(token)
    if not inv or not installation_id:
        return Response(GENERIC, status=404)
    inst = DeviceInstallation.objects.filter(id=installation_id, assignment=inv.assignment).first()
    if not inst:
        return Response(GENERIC, status=404)
    ok, reason = verify_otp(inv, inst, code, request)
    if not ok:
        if reason == 'locked':
            return Response({'detail':'Verification failed.'}, status=400)
        return Response({'detail':'Verification failed.'}, status=400)
    return Response({'status':'OTP_VERIFIED'})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EnrollThrottle])
def enrollment_challenge(request):
    token = request.data.get('token','')
    installation_id = request.data.get('installation_id')
    inv = get_claimable_invitation(token)
    if not inv or not installation_id:
        return Response(GENERIC, status=404)
    inst = DeviceInstallation.objects.filter(id=installation_id, assignment=inv.assignment).first()
    if not inst:
        return Response(GENERIC, status=404)
    if inv.assignment.status in (DeviceAssignment.Status.REVOKED, DeviceAssignment.Status.SUSPENDED):
        return Response(GENERIC, status=403)
    ch = create_challenge(inst)
    return Response({'nonce': ch.nonce, 'expires_at': ch.expires_at})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EnrollThrottle])
def enrollment_complete(request):
    token = request.data.get('token','')
    installation_id = request.data.get('installation_id')
    nonce = request.data.get('nonce','')
    signature = request.data.get('signature','')
    inv = _inv(token)
    if not inv or not installation_id:
        return Response(GENERIC, status=404)
    inst = DeviceInstallation.objects.filter(id=installation_id, assignment=inv.assignment).first()
    if not inst:
        return Response(GENERIC, status=404)
    try:
        inst, assignment = complete_enrollment(inv, inst, nonce, signature, request)
    except ValueError:
        return Response({'detail':'Verification failed.'}, status=400)
    resp = {'status': assignment.status, 'installation_id': str(inst.id), 'active': inst.is_active}
    if inst.is_active:
        resp['device_tokens'] = issue_device_tokens(inst)
    return Response(resp)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EnrollThrottle])
def enrollment_consent(request):
    token = request.data.get('token','')
    installation_id = request.data.get('installation_id')
    policy_version = request.data.get('policy_version','1.0')
    scope = request.data.get('scope', [])
    inv = _inv(token)
    if not inv or not installation_id:
        return Response(GENERIC, status=404)
    inst = DeviceInstallation.objects.filter(id=installation_id, assignment=inv.assignment).first()
    if not inst:
        return Response(GENERIC, status=404)
    # Phase 5: consent is narrow and explicit. Extra or unknown scopes are refused
    # instead of silently granting wider access.
    from apps.monitoring.services import required_consent_scopes
    allowed = required_consent_scopes()
    if not isinstance(scope, list) or not all(isinstance(s, str) for s in scope):
        return Response({'detail': 'scope must be a list of strings.'}, status=400)
    if not allowed.issubset(set(scope)) or not set(scope).issubset(allowed):
        return Response({'detail': f'Consent must contain exactly: {", ".join(sorted(allowed))}.'}, status=400)
    ConsentRecord.objects.create(employee=inv.assignment.employee, assignment=inv.assignment, policy_version=str(policy_version)[:50], scope=scope, ip=ip_of(request))
    InstallationEvent.objects.create(assignment=inv.assignment, event_type=InstallationEvent.EventType.CONSENT_ACCEPTED, metadata={'installation_id':str(inst.id),'policy_version':str(policy_version)[:50]})
    return Response({'status':'CONSENT_RECORDED'})


class IsDevicePrincipal:
    pass

from rest_framework.permissions import BasePermission
class IsDeviceAuthenticated(BasePermission):
    def has_permission(self, request, view):
        return hasattr(request.user, 'installation')

def _managed(assignment):
    from apps.devices.services import is_managed_device
    return is_managed_device(assignment)


@api_view(['GET'])
@authentication_classes([DeviceJWTAuthentication])
@permission_classes([IsDeviceAuthenticated])
def device_status(request):
    inst = request.user.installation
    assignment = inst.assignment
    inst.last_seen_at = timezone.now(); inst.save(update_fields=['last_seen_at','updated_at'])
    heartbeat = Heartbeat.objects.filter(assignment=assignment).order_by('-recorded_at').first()
    installed_release = None
    if inst.installed_version_code:
        installed_release = AppRelease.objects.filter(
            channel=assignment.release_channel, version_code=inst.installed_version_code
        ).order_by('-created_at').first()
    latest_release = AppRelease.objects.filter(
        status=AppRelease.Status.PUBLISHED, channel=assignment.release_channel,
        platform=AppRelease.Platform.ANDROID,
        package_name=getattr(settings, 'APP_PACKAGE_ID', 'com.trackingsystem.kavach'),
    ).order_by('-version_code').first()
    update_available = bool(latest_release and inst.installed_version_code
                            and latest_release.version_code > inst.installed_version_code)
    first = assignment.employee.full_name.strip().split(' ')[0]
    # Non-sensitive, device-authenticated fields only. No personal files/apps/contacts.
    return Response({
        'assignment_status': assignment.status,
        'installation_active': inst.is_active,
        'is_verified': inst.is_verified,
        'is_offline': assignment.is_offline,
        'employee_first_name': first,
        'organization': 'Kavach',
        'installed_version_code': inst.installed_version_code,
        'installed_version_name': installed_release.version_name if installed_release else '',
        'latest_version_name': latest_release.version_name if latest_release else '',
        'device_model': heartbeat.device_model if heartbeat else '',
        'device_management': ('Work-scope only (BYOD)' if assignment.ownership_type == 'BYOD'
                              else 'Company-managed (MOCK provider)' if _managed(assignment)
                              else 'Company-owned, not enrolled in MDM'),
        'last_sync_at': heartbeat.recorded_at if heartbeat else inst.last_seen_at,
        'update_available': update_available,
    })


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EnrollThrottle])
def claim_credentials(request):
    token = request.data.get('token', '')
    installation_id = request.data.get('installation_id')
    nonce = request.data.get('nonce', '')
    signature = request.data.get('signature', '')
    inv = get_claimable_invitation(token)
    if not inv or not installation_id:
        return Response(GENERIC, status=404)
    inst = DeviceInstallation.objects.select_related('assignment', 'assignment__employee').filter(id=installation_id, assignment=inv.assignment).first()
    if not inst:
        return Response(GENERIC, status=404)
    assignment = inst.assignment
    if assignment.status == DeviceAssignment.Status.ADMIN_APPROVAL_PENDING:
        return Response({'status': 'PENDING', 'detail': 'Awaiting admin approval.'}, status=200)
    if assignment.status in (DeviceAssignment.Status.REVOKED, DeviceAssignment.Status.VERIFICATION_FAILED, DeviceAssignment.Status.SUSPENDED):
        return Response(GENERIC, status=403)
    if assignment.status != DeviceAssignment.Status.ACTIVE or not inst.is_verified:
        return Response(GENERIC, status=403)
    if not nonce or not signature:
        return Response({'detail': 'Verification failed.'}, status=400)
    now = timezone.now()
    with transaction.atomic():
        locked_inst = DeviceInstallation.objects.select_for_update().get(pk=inst.pk)
        locked_asg = DeviceAssignment.objects.select_for_update().get(pk=locked_inst.assignment_id)
        ch = EnrollmentChallenge.objects.select_for_update().filter(installation=locked_inst, nonce=nonce, used_at__isnull=True).order_by('-created_at').first()
        if not ch or ch.expires_at <= now:
            InstallationEvent.objects.create(assignment=locked_asg, event_type=InstallationEvent.EventType.VERIFICATION_FAILED, metadata={'reason':'claim_expired_nonce','installation_id':str(locked_inst.id)})
            return Response({'detail': 'Verification failed.'}, status=400)
        if not verify_signature_pem(locked_inst.public_key, nonce, signature):
            SecurityAlert.objects.create(assignment=locked_asg, alert_type=SecurityAlert.AlertType.INVALID_SIGNATURE, severity=SecurityAlert.Severity.HIGH, details={'reason':'claim_bad_signature','installation_id':str(locked_inst.id)})
            from apps.security.services import create_alert
            create_alert(alert_type=SecurityAlert.AlertType.REPEATED_INVALID_TOKEN, severity=SecurityAlert.Severity.HIGH,
                         assignment=locked_asg, details={'reason': 'claim_bad_signature'})
            InstallationEvent.objects.create(assignment=locked_asg, event_type=InstallationEvent.EventType.VERIFICATION_FAILED, metadata={'reason':'claim_bad_signature','installation_id':str(locked_inst.id)})
            return Response({'detail': 'Verification failed.'}, status=400)
        ch.used_at = now
        ch.save(update_fields=['used_at'])
        if locked_asg.status != DeviceAssignment.Status.ACTIVE or not locked_inst.is_verified:
            return Response(GENERIC, status=403)
        locked_inst.is_active = True
        locked_inst.last_seen_at = now
        locked_inst.save(update_fields=['is_active','last_seen_at','updated_at'])
        InstallationEvent.objects.create(assignment=locked_asg, event_type=InstallationEvent.EventType.ENROLLMENT_COMPLETED, metadata={'installation_id':str(locked_inst.id),'via':'claim_credentials'})
        write_audit_log(actor=None, action='DEVICE_CREDENTIALS_CLAIMED', object_type='DeviceInstallation', object_id=locked_inst.id, metadata={'assignment':str(locked_asg.id)}, ip=ip_of(request))
        tokens = issue_device_tokens(locked_inst)
    return Response({'status': 'ACTIVE', 'device_tokens': tokens, 'installation_id': str(locked_inst.id)})
