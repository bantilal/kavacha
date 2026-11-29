import hashlib, secrets
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from django.conf import settings
from django.views.decorators.cache import never_cache
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from apps.accounts.permissions import IsReadOnlyStaff, IsAdminRole
from apps.audit_logs.utils import write_audit_log
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.app_releases.models import AppRelease
from apps.app_releases.storage import get_storage
from apps.installation_events.models import InstallationEvent
from apps.security.models import SecurityAlert
from apps.security.services import create_alert
from .models import EnrollmentInvitation
from .serializers import EnrollmentInvitationSerializer, EnrollmentInvitationCreateSerializer


def ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    return xff.split(',')[0].strip() if xff else request.META.get('REMOTE_ADDR')


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def make_token():
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw), raw[-8:]


class InviteThrottle(AnonRateThrottle):
    rate = '10/min'


class EnrollmentInvitationViewSet(viewsets.ModelViewSet):
    queryset = EnrollmentInvitation.objects.select_related('assignment','assignment__employee','created_by').all()
    serializer_class = EnrollmentInvitationSerializer
    permission_classes = [IsReadOnlyStaff]
    http_method_names = ['get','post','head','options']
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['assignment__employee__full_name','assignment__employee__employee_code','assignment__device_label','token_tail']
    ordering_fields = ['created_at','expires_at']

    def get_queryset(self):
        qs = super().get_queryset()
        s = self.request.query_params.get('status')
        if s:
            now = timezone.now()
            if s == 'ACTIVE':
                qs = qs.filter(revoked_at__isnull=True, redeemed_at__isnull=True, expires_at__gt=now)
            elif s == 'USED':
                qs = qs.filter(redeemed_at__isnull=False)
            elif s == 'REVOKED':
                qs = qs.filter(revoked_at__isnull=False)
            elif s == 'EXPIRED':
                qs = qs.filter(revoked_at__isnull=True, redeemed_at__isnull=True, expires_at__lte=now)
        return qs

    def create(self, request, *args, **kwargs):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        ser = EnrollmentInvitationCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            assignment = DeviceAssignment.objects.select_related('employee').get(id=ser.validated_data['assignment'])
        except DeviceAssignment.DoesNotExist:
            return Response({'detail':'Assignment not found.'}, status=status.HTTP_404_NOT_FOUND)
        if assignment.status == DeviceAssignment.Status.REVOKED:
            return Response({'detail':'Assignment is revoked.'}, status=status.HTTP_400_BAD_REQUEST)
        raw, th, tail = make_token()
        exp = timezone.now() + timedelta(hours=int(ser.validated_data['expires_in_hours']))
        with transaction.atomic():
            inv = EnrollmentInvitation.objects.create(assignment=assignment, token_hash=th, token_tail=tail, expires_at=exp, created_by=request.user)
            InstallationEvent.objects.create(assignment=assignment, event_type=InstallationEvent.EventType.INVITATION_CREATED, metadata={'invitation_id':str(inv.id)})
            write_audit_log(actor=request.user, action='INVITATION_CREATED', object_type='EnrollmentInvitation', object_id=inv.id, metadata={'assignment':str(assignment.id)}, ip=ip(request))
        data = EnrollmentInvitationSerializer(inv).data
        data['invite_url'] = f"{getattr(settings,'FRONTEND_BASE_URL','http://localhost:5173').rstrip('/')}/enroll?token={raw}"
        data['raw_token_once'] = raw
        data['warning'] = 'This link/token is shown only once. Store it securely; only the hash is saved.'
        return Response(data, status=status.HTTP_201_CREATED)

    def _regenerate(self, request, inv):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        if inv.revoked_at or inv.redeemed_at:
            return Response({'detail':'Cannot regenerate a used/revoked invitation.'}, status=status.HTTP_400_BAD_REQUEST)
        raw, th, tail = make_token()
        with transaction.atomic():
            inv.token_hash = th
            inv.token_tail = tail
            inv.expires_at = timezone.now() + timedelta(hours=72)
            inv.link_opened_at = None
            inv.save(update_fields=['token_hash','token_tail','expires_at','link_opened_at','updated_at'])
            InstallationEvent.objects.create(assignment=inv.assignment, event_type=InstallationEvent.EventType.INVITATION_CREATED, metadata={'invitation_id':str(inv.id),'regenerated':True})
            write_audit_log(actor=request.user, action='INVITATION_REGENERATED', object_type='EnrollmentInvitation', object_id=inv.id, metadata={}, ip=ip(request))
        data = EnrollmentInvitationSerializer(inv).data
        data['invite_url'] = f"{getattr(settings,'FRONTEND_BASE_URL','http://localhost:5173').rstrip('/')}/enroll?token={raw}"
        data['raw_token_once'] = raw
        data['warning'] = 'This link/token is shown only once. Store it securely; only the hash is saved.'
        return Response(data)

    @action(detail=True, methods=['post'])
    def regenerate(self, request, pk=None):
        return self._regenerate(request, self.get_object())

    @action(detail=True, methods=['post'])
    def revoke(self, request, pk=None):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        inv = self.get_object()
        if inv.revoked_at:
            return Response(EnrollmentInvitationSerializer(inv).data)
        with transaction.atomic():
            inv.revoked_at = timezone.now()
            inv.save(update_fields=['revoked_at','updated_at'])
            InstallationEvent.objects.create(assignment=inv.assignment, event_type=InstallationEvent.EventType.INVITATION_REVOKED, metadata={'invitation_id':str(inv.id)})
            write_audit_log(actor=request.user, action='INVITATION_REVOKED', object_type='EnrollmentInvitation', object_id=inv.id, metadata={}, ip=ip(request))
        return Response(EnrollmentInvitationSerializer(inv).data)


def _get_invitation_by_raw_token(raw_token: str):
    if not raw_token:
        return None
    return EnrollmentInvitation.objects.select_related('assignment','assignment__employee').filter(token_hash=hash_token(raw_token)).first()


GENERIC_INVITE_ERR = {'detail': 'Invalid or expired invitation.'}


@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([InviteThrottle])
@never_cache
def invite_validate(request):
    token = request.query_params.get('token','')
    inv = _get_invitation_by_raw_token(token)
    if not inv:
        return Response(GENERIC_INVITE_ERR, status=status.HTTP_404_NOT_FOUND)
    now = timezone.now()
    if inv.revoked_at or inv.redeemed_at or inv.expires_at <= now:
        if inv.expires_at <= now and not inv.revoked_at and not inv.redeemed_at:
            InstallationEvent.objects.create(assignment=inv.assignment, event_type=InstallationEvent.EventType.INVITATION_EXPIRED_ATTEMPT, metadata={'invitation_id':str(inv.id)})
            create_alert(alert_type=SecurityAlert.AlertType.EXPIRED_INVITATION_USE, severity=SecurityAlert.Severity.LOW,
                         assignment=inv.assignment, details={'invitation_id': str(inv.id)})
        return Response(GENERIC_INVITE_ERR, status=status.HTTP_404_NOT_FOUND)
    # mark opened once
    if not inv.link_opened_at:
        inv.link_opened_at = now
        inv.save(update_fields=['link_opened_at','updated_at'])
        InstallationEvent.objects.create(assignment=inv.assignment, event_type=InstallationEvent.EventType.LINK_OPENED, metadata={'invitation_id':str(inv.id)})
    first = inv.assignment.employee.full_name.strip().split(' ')[0]
    masked = (first[:1] + '***') if first else '***'
    resp = Response({
        'valid': True,
        'organization': 'Kavach',
        'employee_first_name_masked': masked,
        'expires_at': inv.expires_at,
    })
    resp['Cache-Control'] = 'no-store'
    resp['Referrer-Policy'] = 'no-referrer'
    return resp


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([InviteThrottle])
@never_cache
def invite_download_authorize(request):
    token = request.data.get('token','')
    inv = _get_invitation_by_raw_token(token)
    if not inv:
        return Response(GENERIC_INVITE_ERR, status=status.HTTP_404_NOT_FOUND)
    now = timezone.now()
    if inv.revoked_at or inv.redeemed_at or inv.expires_at <= now:
        if inv.expires_at <= now and not inv.revoked_at and not inv.redeemed_at:
            InstallationEvent.objects.create(assignment=inv.assignment, event_type=InstallationEvent.EventType.INVITATION_EXPIRED_ATTEMPT, metadata={'invitation_id':str(inv.id)})
            create_alert(alert_type=SecurityAlert.AlertType.EXPIRED_INVITATION_USE, severity=SecurityAlert.Severity.LOW,
                         assignment=inv.assignment, details={'invitation_id': str(inv.id)})
        return Response(GENERIC_INVITE_ERR, status=status.HTTP_404_NOT_FOUND)
    assignment = inv.assignment
    if assignment.status == DeviceAssignment.Status.REVOKED:
        return Response(GENERIC_INVITE_ERR, status=status.HTTP_404_NOT_FOUND)
    if assignment.employee.status not in (Employee.Status.ACTIVE, Employee.Status.INVITED):
        return Response(GENERIC_INVITE_ERR, status=status.HTTP_404_NOT_FOUND)
    release = AppRelease.objects.filter(status=AppRelease.Status.PUBLISHED, channel=assignment.release_channel, platform=AppRelease.Platform.ANDROID, package_name=getattr(settings,'APP_PACKAGE_ID','com.trackingsystem.kavach')).order_by('-version_code').first()
    if not release:
        return Response({'detail':'No published release available.'}, status=status.HTTP_404_NOT_FOUND)
    storage = get_storage()
    url = storage.signed_download_url(release.storage_key, ttl=300)
    with transaction.atomic():
        inv.download_count = inv.download_count + 1
        inv.save(update_fields=['download_count','updated_at'])
        InstallationEvent.objects.create(assignment=assignment, event_type=InstallationEvent.EventType.DOWNLOAD_AUTHORIZED, metadata={'invitation_id':str(inv.id),'release_id':str(release.id),'version_code':release.version_code})
    resp = Response({
        'download_url': url,
        'sha256': release.sha256,
        'file_size': release.file_size,
        'version_name': release.version_name,
        'version_code': release.version_code,
        'package_name': release.package_name,
        'expires_in_seconds': 300,
    })
    resp['Cache-Control'] = 'no-store'
    resp['Referrer-Policy'] = 'no-referrer'
    return resp
