"""Phase 8: explicit remote assist, fresh consent, visible stop and full audit."""
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from apps.audit_logs.models import AuditLog
from apps.device_enrollment.device_auth import issue_device_tokens
from apps.device_enrollment.models import DeviceInstallation
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.installation_events.models import InstallationEvent
from apps.remote_assist.models import AssistEvent, AssistSession
from apps.remote_assist.providers import get_provider


@pytest.fixture(autouse=True)
def _fast_throttles(settings, monkeypatch):
    cache.clear()
    rates = {**SimpleRateThrottle.THROTTLE_RATES, 'device_event': '200/minute',
             'user': '1000/minute', 'anon': '1000/minute'}
    monkeypatch.setattr(SimpleRateThrottle, 'THROTTLE_RATES', rates)
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, 'DEFAULT_THROTTLE_RATES': rates}


@pytest.fixture
def assist_env(db):
    User = get_user_model()
    admin = User.objects.create_user(username='p8admin', email='p8admin@test.local', password='Pass12345!', role='SUPER_ADMIN')
    support = User.objects.create_user(username='p8support', email='p8support@test.local', password='Pass12345!', role='SUPPORT_AGENT')
    auditor = User.objects.create_user(username='p8auditor', email='p8auditor@test.local', password='Pass12345!', role='AUDITOR')
    emp = Employee.objects.create(employee_code='P8-1', full_name='Phase Eight', email='p8@example.com', status=Employee.Status.ACTIVE)
    asg = DeviceAssignment.objects.create(employee=emp, device_label='P8 Device',
        ownership_type=DeviceAssignment.OwnershipType.BYOD, status=DeviceAssignment.Status.ACTIVE,
        requires_admin_approval=True, release_channel='development')
    other_asg = DeviceAssignment.objects.create(employee=emp, device_label='P8 Other Device',
        ownership_type=DeviceAssignment.OwnershipType.COMPANY, status=DeviceAssignment.Status.ACTIVE,
        release_channel='production')
    inst = DeviceInstallation.objects.create(assignment=asg, public_key='p8-public', key_fingerprint='p8' * 32,
        app_package='com.trackingsystem.kavach', is_verified=True, is_active=True, installed_version_code=19)
    other = DeviceInstallation.objects.create(assignment=other_asg, public_key='p8-other', key_fingerprint='o8' * 32,
        app_package='com.trackingsystem.kavach', is_verified=True, is_active=True, installed_version_code=19)
    return {
        'admin': admin, 'support': support, 'auditor': auditor, 'emp': emp,
        'asg': asg, 'inst': inst, 'other': other,
        'token': issue_device_tokens(inst)['access'],
        'other_token': issue_device_tokens(other)['access'],
    }


def staff_client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def device_client(token):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return c


def request_session(env, user=None, **overrides):
    body = {'installation_id': str(env['inst'].id), 'reason': 'Employee asked for setup help',
            'mode': 'VIEW_ONLY', 'duration_minutes': 15}
    body.update(overrides)
    return staff_client(user or env['support']).post('/api/v1/admin/remote-assist/sessions/', body, format='json')


def consent(env, session_id, **overrides):
    body = {'session_id': str(session_id), 'consent': True, 'consent_version': '1.0', 'mode': 'VIEW_ONLY'}
    body.update(overrides)
    return device_client(env['token']).post('/api/v1/devices/remote-assist/consent/', body, format='json')


@pytest.mark.django_db
def test_mock_provider_has_no_media_or_recording(assist_env):
    provider = get_provider()
    assert provider.name == 'mock-signaling'
    description = provider.describe()
    assert description['label'] == 'MOCK provider'
    assert description['real_media'] is False and description['recording'] is False
    r = staff_client(assist_env['support']).get('/api/v1/admin/remote-assist/sessions/')
    assert r.status_code == 200 and r.data['provider']['label'] == 'MOCK provider'
    assert r.data['consent_version'] == '1.0' and r.data['max_minutes'] == 15


@pytest.mark.django_db
def test_admin_request_rbac_and_validation(assist_env):
    assert APIClient().get('/api/v1/admin/remote-assist/sessions/').status_code == 401
    assert staff_client(assist_env['auditor']).get('/api/v1/admin/remote-assist/sessions/').status_code == 200
    assert staff_client(assist_env['auditor']).post('/api/v1/admin/remote-assist/sessions/', {}, format='json').status_code == 403
    assert request_session(assist_env, reason='short').status_code == 400
    assert request_session(assist_env, duration_minutes=61).status_code == 400
    assert request_session(assist_env, mode='SCREEN').status_code == 400
    assert request_session(assist_env, installation_id='00000000-0000-0000-0000-000000000000').status_code == 404
    assert AssistSession.objects.count() == 0


@pytest.mark.django_db
def test_request_is_explicit_and_audited(assist_env):
    r = request_session(assist_env)
    assert r.status_code == 201 and r.data['status'] == 'REQUESTED'
    session = AssistSession.objects.get(id=r.data['id'])
    assert session.status == 'REQUESTED' and session.recording_enabled is False
    assert AssistEvent.objects.filter(session=session, event_type=AssistEvent.EventType.REQUESTED).exists()
    assert InstallationEvent.objects.filter(event_type=InstallationEvent.EventType.REMOTE_ASSIST_REQUESTED).exists()
    assert AuditLog.objects.filter(action='REMOTE_ASSIST_REQUESTED', object_id=str(session.id)).exists()
    assert request_session(assist_env).status_code == 409


@pytest.mark.django_db
def test_pending_is_device_scoped_and_recording_is_never_allowed(assist_env):
    request_session(assist_env)
    c = device_client(assist_env['token'])
    r = c.get('/api/v1/devices/remote-assist/pending/')
    assert r.status_code == 200 and r.data['session']['recording_enabled'] is False
    assert device_client(assist_env['other_token']).get('/api/v1/devices/remote-assist/pending/').data['session'] is None
    reject = c.post('/api/v1/devices/remote-assist/consent/',
                    {'session_id': r.data['session']['id'], 'consent': True, 'record': True}, format='json')
    assert reject.status_code == 400 and 'Recording' in reject.data['detail']
    assert AssistSession.objects.get().status == 'REQUESTED'


@pytest.mark.django_db
def test_decline_is_employee_controlled_and_audited(assist_env):
    session_id = request_session(assist_env).data['id']
    r = device_client(assist_env['token']).post('/api/v1/devices/remote-assist/consent/',
                                               {'session_id': session_id, 'consent': False}, format='json')
    assert r.status_code == 200 and r.data['status'] == 'DECLINED'
    assert AssistEvent.objects.filter(event_type=AssistEvent.EventType.DECLINED).exists()
    assert AuditLog.objects.filter(action='REMOTE_ASSIST_DECLINED', actor=None,
                                   metadata__actor='employee-device').exists()


@pytest.mark.django_db
def test_fresh_view_only_consent_starts_mock_session(assist_env):
    session_id = request_session(assist_env).data['id']
    bad_version = consent(assist_env, session_id, consent_version='0.9')
    assert bad_version.status_code == 400 and 'version' in bad_version.data['detail']
    r = consent(assist_env, session_id)
    assert r.status_code == 201
    assert r.data['status'] == 'ACTIVE' and r.data['active_mode'] == 'VIEW_ONLY'
    assert r.data['provider'] == 'mock-signaling' and r.data['token'] is None and r.data['join_url'] is None
    assert r.data['recording_enabled'] is False
    session = AssistSession.objects.get(id=session_id)
    assert session.consent_at and session.started_at and session.consent_version == '1.0'
    assert session.accessibility_consent is False
    assert AssistEvent.objects.filter(session=session, event_type__in=[
        AssistEvent.EventType.CONSENTED, AssistEvent.EventType.STARTED]).count() == 2
    assert AuditLog.objects.filter(action='REMOTE_ASSIST_STARTED',
                                   metadata__accessibility_consent=False).exists()
    active = device_client(assist_env['token']).get('/api/v1/devices/remote-assist/active/')
    assert active.data['session']['recording_enabled'] is False
    assert 'no screen' in active.data['session']['note'].lower()
    assert device_client(assist_env['other_token']).get('/api/v1/devices/remote-assist/active/').data['session'] is None


@pytest.mark.django_db
def test_control_requires_request_and_explicit_accessibility_consent(assist_env):
    view_id = request_session(assist_env).data['id']
    escalate = consent(assist_env, view_id, mode='CONTROL', accessibility_consent=True, accessibility_enabled=True)
    assert escalate.status_code == 403 and 'CONTROL explicitly' in escalate.data['detail']
    # Only one pending session is allowed per installation.
    assert request_session(assist_env, mode='CONTROL').status_code == 409
    device_client(assist_env['token']).post('/api/v1/devices/remote-assist/consent/',
                                            {'session_id': view_id, 'consent': False}, format='json')
    control_id = request_session(assist_env, mode='CONTROL').data['id']
    assert consent(assist_env, control_id, mode='CONTROL').status_code == 400
    assert consent(assist_env, control_id, mode='CONTROL', accessibility_consent=True).status_code == 400
    r = consent(assist_env, control_id, mode='CONTROL', accessibility_consent=True, accessibility_enabled=True)
    assert r.status_code == 201 and r.data['active_mode'] == 'CONTROL'
    assert AssistSession.objects.get(id=control_id).accessibility_consent is True


@pytest.mark.django_db
def test_visible_stop_is_available_to_employee_and_admin(assist_env):
    session_id = request_session(assist_env).data['id']
    consent(assist_env, session_id)
    stop = device_client(assist_env['token']).post('/api/v1/devices/remote-assist/stop/',
                                                  {'session_id': session_id, 'reason': 'Employee stopped'}, format='json')
    assert stop.status_code == 200 and stop.data['status'] == 'STOPPED'
    assert AssistSession.objects.get(id=session_id).stopped_at
    assert AuditLog.objects.filter(action='REMOTE_ASSIST_STOPPED', metadata__by='employee').exists()
    assert device_client(assist_env['token']).post('/api/v1/devices/remote-assist/stop/',
                                                   {'session_id': session_id}, format='json').status_code == 409
    session2 = request_session(assist_env).data['id']
    consent(assist_env, session2)
    admin_stop = staff_client(assist_env['admin']).post(
        f'/api/v1/admin/remote-assist/sessions/{session2}/stop/', {'reason': 'Support finished'}, format='json')
    assert admin_stop.status_code == 200
    assert AuditLog.objects.filter(action='REMOTE_ASSIST_STOPPED', metadata__by='admin').exists()
    assert staff_client(assist_env['auditor']).post(
        f'/api/v1/admin/remote-assist/sessions/{session2}/stop/', {}, format='json').status_code == 403


@pytest.mark.django_db
def test_livekit_stub_refuses_without_credentials(assist_env, settings):
    settings.REMOTE_ASSIST_PROVIDER = 'livekit'
    request_session(assist_env)
    session_id = AssistSession.objects.get().id
    r = consent(assist_env, session_id)
    assert r.status_code == 502 and 'not implemented' in r.data['detail']
    assert AssistSession.objects.get(id=session_id).status == 'FAILED'
    assert AuditLog.objects.filter(action='REMOTE_ASSIST_FAILED').exists()
    assert AssistEvent.objects.filter(event_type=AssistEvent.EventType.FAILED).exists()
    assert AssistSession.objects.get(id=session_id).provider_room == ''


@pytest.mark.django_db
def test_expired_request_is_not_consented(assist_env):
    session_id = request_session(assist_env).data['id']
    session = AssistSession.objects.get(id=session_id)
    session.expires_at = timezone.now() - timezone.timedelta(minutes=1)
    session.save(update_fields=['expires_at'])
    assert device_client(assist_env['token']).get('/api/v1/devices/remote-assist/pending/').data['session'] is None
    assert AssistSession.objects.get(id=session_id).status == 'EXPIRED'
    r = consent(assist_env, session_id)
    assert r.status_code == 409 and 'expired' in r.data['detail'].lower()


@pytest.mark.django_db
def test_assist_events_are_append_only(assist_env):
    session_id = request_session(assist_env).data['id']
    event = AssistEvent.objects.create(session_id=session_id, event_type=AssistEvent.EventType.REQUESTED)
    with pytest.raises(RuntimeError):
        event.save()
    with pytest.raises(RuntimeError):
        event.delete()
