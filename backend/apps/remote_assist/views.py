"""Phase 8 remote assist: explicit request, fresh consent, visible stop, full audit.

There is no screen/keystroke/camera/microphone capture path and no recording setting.
The provider only creates signaling room metadata; all media work remains out of scope.
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit_logs.utils import write_audit_log
from apps.device_enrollment.device_auth import DeviceJWTAuthentication
from apps.device_enrollment.device_views import InstallationRateThrottle
from apps.device_enrollment.models import DeviceInstallation
from apps.installation_events.models import InstallationEvent

from .models import AssistEvent, AssistSession
from .providers import ProviderUnavailable, get_provider

ET = AssistEvent.EventType
IET = InstallationEvent.EventType


def client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    return forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR')


def audit_actor(request):
    """Only real admin users can be FK actors; device principals are recorded in metadata."""
    user = getattr(request, 'user', None)
    if not user or not getattr(user, 'is_authenticated', False) or hasattr(user, 'installation'):
        return None
    return user


def audit(*, request, action, session, metadata):
    actor = audit_actor(request)
    return write_audit_log(
        actor=actor,
        action=action,
        object_type='AssistSession',
        object_id=session.id,
        metadata={'installation_id': str(session.installation_id),
                  'actor': getattr(actor, 'email', '') or 'employee-device', **metadata},
        ip=client_ip(request),
    )


def add_event(session, event_type, request=None, **metadata):
    actor = audit_actor(request) if request is not None else None
    return AssistEvent.objects.create(session=session, event_type=event_type, actor=actor, metadata=metadata)


def add_installation_event(session, event_type, **metadata):
    return InstallationEvent.objects.create(
        assignment=session.installation.assignment,
        event_type=event_type,
        metadata={'session_id': str(session.id), **metadata},
    )


class CanRequestAssist(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated
                    and request.user.role in ('SUPER_ADMIN', 'ORG_ADMIN', 'SUPPORT_AGENT'))


class CanReadAssist(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated
                    and request.user.role in ('SUPER_ADMIN', 'ORG_ADMIN', 'SUPPORT_AGENT', 'AUDITOR'))


class AdminAssistSessionView(APIView):
    """GET list / POST an explicit support request. The employee must still consent."""

    def get_permissions(self):
        return [CanRequestAssist()] if self.request.method == 'POST' else [CanReadAssist()]

    def get(self, request):
        rows = []
        qs = AssistSession.objects.select_related(
            'installation', 'installation__assignment', 'installation__assignment__employee', 'requested_by')
        for s in qs:
            rows.append({
                'id': str(s.id), 'installation_id': str(s.installation_id),
                'employee': s.installation.assignment.employee.full_name,
                'employee_code': s.installation.assignment.employee.employee_code,
                'device_label': s.installation.assignment.device_label,
                'ownership_type': s.installation.assignment.ownership_type,
                'status': s.status, 'requested_mode': s.requested_mode, 'active_mode': s.active_mode,
                'reason': s.reason, 'duration_minutes': s.duration_minutes,
                'requested_by': s.requested_by.email if s.requested_by else '',
                'consent_at': s.consent_at, 'consent_version': s.consent_version,
                'accessibility_consent': s.accessibility_consent,
                'started_at': s.started_at, 'expires_at': s.expires_at,
                'stopped_at': s.stopped_at, 'stop_reason': s.stop_reason,
                'provider': s.provider, 'provider_room': s.provider_room,
                'recording_enabled': s.recording_enabled, 'created_at': s.created_at,
            })
        return Response({
            'provider': get_provider().describe(),
            'max_minutes': int(getattr(settings, 'REMOTE_ASSIST_MAX_MINUTES', 15)),
            'consent_version': getattr(settings, 'REMOTE_ASSIST_CONSENT_VERSION', '1.0'),
            'results': rows,
        })

    def post(self, request):
        installation_id = request.data.get('installation_id')
        inst = DeviceInstallation.objects.select_related('assignment', 'assignment__employee').filter(id=installation_id).first()
        if not inst:
            return Response({'detail': 'Installation not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not inst.is_active or not inst.is_verified:
            return Response({'detail': 'Only active, verified installations can be requested.'}, status=status.HTTP_409_CONFLICT)
        if inst.assignment.status not in ('ACTIVE',):
            return Response({'detail': 'Only active assignments can be requested.'}, status=status.HTTP_409_CONFLICT)
        if AssistSession.objects.filter(installation=inst, status__in=(
                AssistSession.Status.REQUESTED, AssistSession.Status.ACTIVE)).exists():
            return Response({'detail': 'A session is already waiting or active for this device.'}, status=status.HTTP_409_CONFLICT)
        mode = request.data.get('mode', AssistSession.Mode.VIEW_ONLY)
        if mode not in AssistSession.Mode.values:
            return Response({'detail': 'mode must be VIEW_ONLY or CONTROL.'}, status=status.HTTP_400_BAD_REQUEST)
        reason = str(request.data.get('reason', '')).strip()
        if len(reason) < 8 or len(reason) > 500:
            return Response({'detail': 'A reason of at least 8 characters is required.'}, status=status.HTTP_400_BAD_REQUEST)
        maximum = int(getattr(settings, 'REMOTE_ASSIST_MAX_MINUTES', 15))
        try:
            duration = int(request.data.get('duration_minutes', maximum))
        except (TypeError, ValueError):
            return Response({'detail': 'duration_minutes must be an integer.'}, status=status.HTTP_400_BAD_REQUEST)
        if duration < 1 or duration > maximum:
            return Response({'detail': f'duration_minutes must be between 1 and {maximum}.'}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            session = AssistSession.objects.create(
                installation=inst, requested_by=request.user, status=AssistSession.Status.REQUESTED,
                requested_mode=mode, reason=reason, duration_minutes=duration,
                expires_at=timezone.now() + timedelta(minutes=duration),
            )
            add_event(session, ET.REQUESTED, request, mode=mode, reason=reason,
                      duration_minutes=duration, recording=False)
            add_installation_event(session, IET.REMOTE_ASSIST_REQUESTED, mode=mode, duration_minutes=duration)
            audit(request=request, action='REMOTE_ASSIST_REQUESTED', session=session,
                  metadata={'mode': mode, 'reason': reason, 'duration_minutes': duration})
        return Response({'id': str(session.id), 'status': session.status, 'expires_at': session.expires_at},
                        status=status.HTTP_201_CREATED)


class AdminAssistStopView(APIView):
    permission_classes = [CanRequestAssist]

    def post(self, request, pk):
        session = AssistSession.objects.filter(pk=pk).first()
        if not session:
            return Response({'detail': 'Session not found.'}, status=status.HTTP_404_NOT_FOUND)
        if session.status != AssistSession.Status.ACTIVE:
            return Response({'detail': 'Only an active session can be stopped.'}, status=status.HTTP_409_CONFLICT)
        reason = str(request.data.get('reason', 'Stopped by administrator'))[:300]
        with transaction.atomic():
            session.status = AssistSession.Status.STOPPED
            session.stopped_at = timezone.now()
            session.stop_reason = reason
            session.stopped_by = request.user
            session.save(update_fields=['status', 'stopped_at', 'stop_reason', 'stopped_by'])
            add_event(session, ET.STOPPED, request, reason=reason, by='admin')
            add_installation_event(session, IET.REMOTE_ASSIST_STOPPED, by='admin', reason=reason)
            audit(request=request, action='REMOTE_ASSIST_STOPPED', session=session,
                  metadata={'reason': reason, 'by': 'admin'})
        return Response({'id': str(session.id), 'status': session.status, 'stopped_at': session.stopped_at})


class AdminAssistEventsView(APIView):
    permission_classes = [CanReadAssist]

    def get(self, request, pk):
        session = AssistSession.objects.filter(pk=pk).first()
        if not session:
            return Response({'detail': 'Session not found.'}, status=status.HTTP_404_NOT_FOUND)
        rows = [{
            'id': str(e.id), 'event_type': e.event_type,
            'actor': e.actor.email if e.actor else '',
            'metadata': e.metadata, 'created_at': e.created_at,
        } for e in AssistEvent.objects.filter(session=session)]
        return Response({'session_id': str(session.id), 'results': rows})


class DeviceAssistBase(APIView):
    authentication_classes = [DeviceJWTAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [InstallationRateThrottle]


class DeviceAssistPendingView(DeviceAssistBase):
    """Only a request for THIS installation is visible to the device."""

    def get(self, request):
        session = AssistSession.objects.filter(
            installation=request.user.installation,
            status=AssistSession.Status.REQUESTED,
        ).order_by('-created_at').first()
        if not session or (session.expires_at and timezone.now() > session.expires_at):
            if session:
                with transaction.atomic():
                    session.status = AssistSession.Status.EXPIRED
                    session.save(update_fields=['status'])
                    add_event(session, ET.EXPIRED, request, reason='Request expired before consent')
                    add_installation_event(session, IET.REMOTE_ASSIST_EXPIRED, reason='before consent')
                    audit(request=request, action='REMOTE_ASSIST_EXPIRED', session=session,
                          metadata={'reason': 'before consent'})
            return Response({'session': None, 'provider': get_provider().describe()})
        return Response({
            'session': {
                'id': str(session.id), 'requested_mode': session.requested_mode,
                'reason': session.reason, 'duration_minutes': session.duration_minutes,
                'expires_at': session.expires_at,
                'requested_by': session.requested_by.email if session.requested_by else '',
                'consent_version': getattr(settings, 'REMOTE_ASSIST_CONSENT_VERSION', '1.0'),
                'recording_enabled': False,
                'note': 'Fresh consent is required for every session. No recording, silent access, '
                        'camera, microphone or screen capture is possible.',
            },
            'provider': get_provider().describe(),
        })


class DeviceAssistConsentView(DeviceAssistBase):
    """VIEW_ONLY first; CONTROL only with explicit accessibility consent."""

    def post(self, request):
        if request.data.get('record') or request.data.get('recording'):
            return Response({'detail': 'Recording is never supported.'}, status=status.HTTP_400_BAD_REQUEST)
        session = AssistSession.objects.filter(
            id=request.data.get('session_id'), installation=request.user.installation).first()
        if not session:
            return Response({'detail': 'Session not found.'}, status=status.HTTP_404_NOT_FOUND)
        if request.data.get('consent') is not True:
            with transaction.atomic():
                session.status = AssistSession.Status.DECLINED
                session.stopped_at = timezone.now()
                session.save(update_fields=['status', 'stopped_at'])
                add_event(session, ET.DECLINED, request, by='employee')
                add_installation_event(session, IET.REMOTE_ASSIST_DECLINED, by='employee')
                audit(request=request, action='REMOTE_ASSIST_DECLINED', session=session, metadata={})
            return Response({'status': session.status})
        if session.status == AssistSession.Status.EXPIRED:
            return Response({'detail': 'This request has expired. Ask for a new session.'}, status=status.HTTP_409_CONFLICT)
        if session.status != AssistSession.Status.REQUESTED:
            return Response({'detail': 'Only a pending session can be consented to.'}, status=status.HTTP_409_CONFLICT)
        if session.expires_at and timezone.now() > session.expires_at:
            with transaction.atomic():
                session.status = AssistSession.Status.EXPIRED
                session.save(update_fields=['status'])
                add_event(session, ET.EXPIRED, request, reason='Consent arrived after expiry')
                add_installation_event(session, IET.REMOTE_ASSIST_EXPIRED, reason='late consent')
                audit(request=request, action='REMOTE_ASSIST_EXPIRED', session=session, metadata={'reason': 'late consent'})
            return Response({'detail': 'This request has expired. Ask for a new session.'}, status=status.HTTP_409_CONFLICT)
        version = getattr(settings, 'REMOTE_ASSIST_CONSENT_VERSION', '1.0')
        if str(request.data.get('consent_version', '')) != version:
            return Response({'detail': f'Fresh consent to version {version} is required.'}, status=status.HTTP_400_BAD_REQUEST)
        mode = request.data.get('mode', AssistSession.Mode.VIEW_ONLY)
        if mode not in AssistSession.Mode.values:
            return Response({'detail': 'mode must be VIEW_ONLY or CONTROL.'}, status=status.HTTP_400_BAD_REQUEST)
        if mode != session.requested_mode:
            return Response({'detail': 'The support agent must request CONTROL explicitly.'}, status=status.HTTP_403_FORBIDDEN)
        if mode == AssistSession.Mode.CONTROL:
            if request.data.get('accessibility_consent') is not True:
                return Response({'detail': 'Remote control requires explicit Android accessibility consent.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if request.data.get('accessibility_enabled') is not True:
                return Response({'detail': 'Enable the Kavach Assist accessibility service in Android Settings first.'},
                                status=status.HTTP_400_BAD_REQUEST)
        provider = get_provider()
        try:
            room = provider.create_room(session=session, mode=mode)
        except ProviderUnavailable as exc:
            with transaction.atomic():
                session.status = AssistSession.Status.FAILED
                session.save(update_fields=['status'])
                add_event(session, ET.FAILED, request, reason=str(exc))
                add_installation_event(session, IET.REMOTE_ASSIST_FAILED, reason=str(exc)[:300])
                audit(request=request, action='REMOTE_ASSIST_FAILED', session=session, metadata={'reason': str(exc)})
            return Response({'detail': str(exc), 'status': 'FAILED'}, status=status.HTTP_502_BAD_GATEWAY)
        now = timezone.now()
        with transaction.atomic():
            session.status = AssistSession.Status.ACTIVE
            session.active_mode = mode
            session.consent_at = now
            session.consent_version = version
            session.accessibility_consent = (mode == AssistSession.Mode.CONTROL)
            session.started_at = now
            session.expires_at = now + timedelta(minutes=session.duration_minutes)
            session.provider = provider.name
            session.provider_room = str(room.get('room', ''))[:120]
            session.provider_detail = str(room.get('detail', ''))[:2000]
            session.save(update_fields=['status', 'active_mode', 'consent_at', 'consent_version',
                                        'accessibility_consent', 'started_at', 'expires_at',
                                        'provider', 'provider_room', 'provider_detail'])
            add_event(session, ET.CONSENTED, request, mode=mode, version=version, by='employee',
                      accessibility_consent=session.accessibility_consent)
            add_event(session, ET.STARTED, request, mode=mode, provider=provider.name, recording=False)
            add_installation_event(session, IET.REMOTE_ASSIST_CONSENTED, mode=mode, version=version)
            add_installation_event(session, IET.REMOTE_ASSIST_STARTED, mode=mode, provider=provider.name)
            audit(request=request, action='REMOTE_ASSIST_STARTED', session=session,
                  metadata={'mode': mode, 'consent_version': version, 'provider': provider.name,
                            'accessibility_consent': session.accessibility_consent})
        return Response({
            'id': str(session.id), 'status': session.status, 'active_mode': session.active_mode,
            'provider': provider.name, 'provider_room': session.provider_room,
            'token': room.get('token'), 'join_url': room.get('join_url'),
            'expires_at': session.expires_at, 'recording_enabled': False,
            'note': room.get('detail', ''),
        }, status=status.HTTP_201_CREATED)


class DeviceAssistStopView(DeviceAssistBase):
    """The employee's visible Stop is always available and always wins."""

    def post(self, request):
        session = AssistSession.objects.filter(
            id=request.data.get('session_id'), installation=request.user.installation).first()
        if not session:
            return Response({'detail': 'Session not found.'}, status=status.HTTP_404_NOT_FOUND)
        if session.status != AssistSession.Status.ACTIVE:
            return Response({'detail': 'Only an active session can be stopped.'}, status=status.HTTP_409_CONFLICT)
        reason = str(request.data.get('reason', 'Stopped by employee'))[:300]
        with transaction.atomic():
            session.status = AssistSession.Status.STOPPED
            session.stopped_at = timezone.now()
            session.stop_reason = reason
            session.save(update_fields=['status', 'stopped_at', 'stop_reason'])
            add_event(session, ET.STOPPED, request, reason=reason, by='employee')
            add_installation_event(session, IET.REMOTE_ASSIST_STOPPED, by='employee', reason=reason)
            audit(request=request, action='REMOTE_ASSIST_STOPPED', session=session,
                  metadata={'reason': reason, 'by': 'employee'})
        return Response({'status': session.status, 'stopped_at': session.stopped_at})


class DeviceAssistActiveView(DeviceAssistBase):
    def get(self, request):
        session = AssistSession.objects.filter(
            installation=request.user.installation,
            status=AssistSession.Status.ACTIVE,
        ).order_by('-started_at').first()
        if not session:
            return Response({'session': None, 'provider': get_provider().describe()})
        return Response({
            'session': {
                'id': str(session.id), 'active_mode': session.active_mode,
                'started_at': session.started_at, 'expires_at': session.expires_at,
                'provider': session.provider, 'provider_room': session.provider_room,
                'recording_enabled': False,
                'note': 'MOCK signaling only: no screen, camera, microphone or audio is captured.',
            },
            'provider': get_provider().describe(),
        })
