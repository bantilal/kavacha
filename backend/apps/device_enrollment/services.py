import hashlib, secrets, base64
from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.db import transaction
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature
from apps.devices.models import DeviceAssignment
from apps.devices.services import transition_assignment, is_managed_device
from apps.installation_events.models import InstallationEvent
from apps.audit_logs.utils import write_audit_log
from apps.security.models import SecurityAlert
from .models import EnrollmentInvitation, DeviceInstallation, OtpChallenge, EnrollmentChallenge, ConsentRecord


def ip_of(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    return xff.split(',')[0].strip() if xff else request.META.get('REMOTE_ADDR')


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def hash_code(code: str) -> str:
    return hashlib.sha256(f"otp:{code}".encode()).hexdigest()


def make_otp():
    code = f"{secrets.randbelow(1000000):06d}"
    return code, hash_code(code)


def _lookup_invitation(raw_token):
    if not raw_token:
        return None
    return EnrollmentInvitation.objects.select_related('assignment', 'assignment__employee').filter(token_hash=hash_token(raw_token)).first()


def get_valid_invitation(raw_token):
    inv = _lookup_invitation(raw_token)
    if not inv:
        return None
    now = timezone.now()
    if inv.revoked_at or inv.redeemed_at or inv.expires_at <= now:
        return None
    if inv.assignment.status == DeviceAssignment.Status.REVOKED:
        return None
    return inv


def get_claimable_invitation(raw_token):
    inv = _lookup_invitation(raw_token)
    if not inv:
        return None
    now = timezone.now()
    if inv.revoked_at or inv.expires_at <= now:
        return None
    if inv.assignment.status == DeviceAssignment.Status.REVOKED:
        return None
    return inv


def public_key_fingerprint(pem: str) -> str:
    return hashlib.sha256(pem.strip().encode()).hexdigest()


def verify_signature_pem(public_pem: str, nonce: str, signature_b64: str) -> bool:
    try:
        pub = serialization.load_pem_public_key(public_pem.encode())
        sig = base64.b64decode(signature_b64)
        pub.verify(sig, nonce.encode(), ec.ECDSA(hashes.SHA256()))
        return True
    except Exception:
        return False


def create_installation(invitation, app_package, version_code, public_key_pem, request):
    assignment = invitation.assignment
    expected_pkg = getattr(settings, 'APP_PACKAGE_ID', 'com.trackingsystem.kavach')
    if app_package != expected_pkg:
        raise ValueError('Invalid app package.')
    fp = public_key_fingerprint(public_key_pem)
    with transaction.atomic():
        inst, created = DeviceInstallation.objects.get_or_create(
            key_fingerprint=fp,
            defaults={
                'assignment': assignment,
                'public_key': public_key_pem.strip(),
                'installed_version_code': version_code,
                'app_package': app_package,
                'first_launch_at': timezone.now(),
                'last_seen_at': timezone.now(),
            }
        )
        if not created:
            # same key cannot be rebound to different assignment
            if inst.assignment_id != assignment.id:
                from apps.security.services import create_alert
                create_alert(alert_type=SecurityAlert.AlertType.WRONG_DEVICE, severity=SecurityAlert.Severity.HIGH,
                             assignment=assignment, details={'reason': 'device_key_registered_elsewhere'})
                raise ValueError('Device key already registered.')
            inst.installed_version_code = version_code
            inst.last_seen_at = timezone.now()
            inst.save(update_fields=['installed_version_code','last_seen_at','updated_at'])
        InstallationEvent.objects.create(assignment=assignment, event_type=InstallationEvent.EventType.FIRST_LAUNCH, metadata={'installation_id': str(inst.id), 'app_package': app_package, 'version_code': version_code})
        transition_assignment(assignment, DeviceAssignment.Status.ENROLLMENT_PENDING, actor=None, event_type=None, metadata={'source':'enrollment_start'}, ip=ip_of(request))
    return inst


def send_otp(invitation, installation, request):
    now = timezone.now()
    cooldown = int(getattr(settings,'OTP_RESEND_COOLDOWN_SECONDS',60))
    latest = OtpChallenge.objects.filter(invitation=invitation, installation=installation).order_by('-created_at').first()
    if latest and latest.resend_available_at and latest.resend_available_at > now and not latest.consumed_at:
        return False, int((latest.resend_available_at - now).total_seconds()), None
    code, code_hash = make_otp()
    exp = now + timedelta(minutes=int(getattr(settings,'OTP_EXP_MINUTES',10)))
    OtpChallenge.objects.create(invitation=invitation, installation=installation, code_hash=code_hash, expires_at=exp, max_attempts=int(getattr(settings,'OTP_MAX_ATTEMPTS',5)), resend_available_at=now+timedelta(seconds=cooldown))
    # dev: console backend prints email; send ONLY to registered admin contact (employee.email)
    send_mail('Kavach enrollment OTP', f'Your Kavach OTP is {code}. It expires in {int(getattr(settings,"OTP_EXP_MINUTES",10))} minutes.', getattr(settings,'DEFAULT_FROM_EMAIL','noreply@kavach.local'), [invitation.assignment.employee.email], fail_silently=False)
    dev_mode = bool(getattr(settings, 'DEV_SHOW_OTP', False)) and bool(getattr(settings, 'DEBUG', False))
    channel = 'dev_display' if dev_mode else 'email'
    InstallationEvent.objects.create(assignment=invitation.assignment, event_type=InstallationEvent.EventType.OTP_SENT, metadata={'installation_id': str(installation.id) if installation else None, 'channel': channel, 'dev_mode': dev_mode})
    write_audit_log(actor=None, action='OTP_SENT', object_type='DeviceAssignment', object_id=invitation.assignment_id, metadata={'installation_id': str(installation.id) if installation else None, 'channel': channel, 'dev_mode': dev_mode}, ip=ip_of(request))
    return True, 0, (code if dev_mode else None)


def verify_otp(invitation, installation, code, request):
    now = timezone.now()
    challenge = OtpChallenge.objects.filter(invitation=invitation, installation=installation, consumed_at__isnull=True).order_by('-created_at').first()
    if not challenge or challenge.expires_at <= now:
        return False, 'invalid'
    if challenge.attempts >= challenge.max_attempts:
        SecurityAlert.objects.create(assignment=invitation.assignment, alert_type=SecurityAlert.AlertType.OTP_LOCKOUT, severity=SecurityAlert.Severity.HIGH, details={'installation_id': str(installation.id) if installation else None})
        InstallationEvent.objects.create(assignment=invitation.assignment, event_type=InstallationEvent.EventType.OTP_FAILED, metadata={'reason':'locked'})
        return False, 'locked'
    if not secrets.compare_digest(challenge.code_hash, hash_code(code or '')):
        challenge.attempts += 1
        challenge.save(update_fields=['attempts'])
        if challenge.attempts >= challenge.max_attempts:
            SecurityAlert.objects.create(assignment=invitation.assignment, alert_type=SecurityAlert.AlertType.OTP_LOCKOUT, severity=SecurityAlert.Severity.HIGH, details={'installation_id': str(installation.id) if installation else None})
            InstallationEvent.objects.create(assignment=invitation.assignment, event_type=InstallationEvent.EventType.OTP_FAILED, metadata={'reason':'locked'})
            return False, 'locked'
        return False, 'invalid'
    challenge.consumed_at = now
    challenge.save(update_fields=['consumed_at'])
    InstallationEvent.objects.create(assignment=invitation.assignment, event_type=InstallationEvent.EventType.OTP_VERIFIED, metadata={'installation_id': str(installation.id) if installation else None})
    return True, 'ok'


def create_challenge(installation):
    nonce = secrets.token_urlsafe(32)
    exp = timezone.now() + timedelta(minutes=int(getattr(settings,'ENROLLMENT_CHALLENGE_EXP_MINUTES',2)))
    ch = EnrollmentChallenge.objects.create(installation=installation, nonce=nonce, expires_at=exp)
    return ch


def complete_enrollment(invitation, installation, nonce, signature_b64, request):
    now = timezone.now()
    failure = None
    try:
        with transaction.atomic():
            inv = EnrollmentInvitation.objects.select_for_update().get(pk=invitation.pk)
            inst = DeviceInstallation.objects.select_for_update().get(pk=installation.pk)
            assignment = DeviceAssignment.objects.select_for_update().get(pk=inv.assignment_id)
            ch = EnrollmentChallenge.objects.select_for_update().filter(installation=inst, nonce=nonce, used_at__isnull=True).order_by('-created_at').first()
            if not ch or ch.expires_at <= now:
                failure = ('INVALID_SIGNATURE', 'expired_nonce', assignment, inst)
                raise ValueError('invalid')
            if not verify_signature_pem(inst.public_key, nonce, signature_b64):
                failure = ('INVALID_SIGNATURE', 'bad_signature', assignment, inst)
                raise ValueError('invalid')
            # OTP must be verified
            otp_ok = OtpChallenge.objects.filter(invitation=inv, installation=inst, consumed_at__isnull=False).exists()
            if not otp_ok:
                raise ValueError('invalid')
            ch.used_at = now
            ch.save(update_fields=['used_at'])
            inst.is_verified = True
            inst.last_seen_at = now
            inst.save(update_fields=['is_verified','last_seen_at','updated_at'])

            # enforce allowed active installations per assignment
            active_count = DeviceInstallation.objects.select_for_update().filter(assignment=assignment, is_active=True).exclude(pk=inst.pk).count()
            if active_count >= 1 and not assignment.allow_multiple_devices:
                failure = ('ENROLLMENT_LIMIT', 'limit', assignment, inst)
                raise ValueError('limit')

            # redeem invitation only on successful completion
            if inv.redeemed_at:
                # one invitation = one successful enrollment
                if not inst.is_active:
                    raise ValueError('invalid')
            inv.redeemed_at = inv.redeemed_at or now
            inv.save(update_fields=['redeemed_at','updated_at'])

            # determine next state
            needs_approval = assignment.requires_admin_approval or assignment.ownership_type == DeviceAssignment.OwnershipType.BYOD
            if assignment.ownership_type == DeviceAssignment.OwnershipType.COMPANY:
                # Phase 7 stub hook
                if not is_managed_device(assignment):
                    needs_approval = True
            if needs_approval:
                transition_assignment(assignment, DeviceAssignment.Status.ADMIN_APPROVAL_PENDING, actor=None, event_type=InstallationEvent.EventType.AWAITING_APPROVAL, metadata={'installation_id':str(inst.id)}, ip=ip_of(request))
                inst.is_active = False
                inst.save(update_fields=['is_active','updated_at'])
            else:
                inst.is_active = True
                inst.save(update_fields=['is_active','updated_at'])
                transition_assignment(assignment, DeviceAssignment.Status.ACTIVE, actor=None, event_type=InstallationEvent.EventType.ENROLLMENT_COMPLETED, metadata={'installation_id':str(inst.id)}, ip=ip_of(request))
            InstallationEvent.objects.create(assignment=assignment, event_type=InstallationEvent.EventType.KEY_VERIFIED, metadata={'installation_id':str(inst.id)})
            return inst, assignment
    except ValueError:
        if failure:
            alert_type, reason, assignment, inst = failure
            SecurityAlert.objects.create(assignment=assignment, alert_type=alert_type, severity=SecurityAlert.Severity.HIGH, details={'reason':reason,'installation_id':str(inst.id)})
            InstallationEvent.objects.create(assignment=assignment, event_type=InstallationEvent.EventType.VERIFICATION_FAILED, metadata={'reason':reason})
        raise
