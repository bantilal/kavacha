"""Phase 9: pilot readiness, RBAC facts, audit export and explicit re-enrol."""
import hashlib
import json
from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.checks import Error
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from apps.audit_logs.models import AuditLog
from apps.device_enrollment.models import DeviceInstallation, EnrollmentInvitation
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.installation_events.models import InstallationEvent
from apps.pilot.checks import check_production_configuration
from apps.remote_assist.models import AssistEvent, AssistSession


@pytest.fixture(autouse=True)
def _fast_throttles(settings, monkeypatch):
    cache.clear()
    rates = {**SimpleRateThrottle.THROTTLE_RATES, 'user': '1000/minute', 'anon': '1000/minute', 'pilot': '1000/minute'}
    monkeypatch.setattr(SimpleRateThrottle, 'THROTTLE_RATES', rates)
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, 'DEFAULT_THROTTLE_RATES': rates}


@pytest.fixture
def pilot_env(db):
    User = get_user_model()
    users = {
        'sa': User.objects.create_user(username='p9sa', email='p9sa@test.local', password='Pass12345!', role='SUPER_ADMIN'),
        'oa': User.objects.create_user(username='p9oa', email='p9oa@test.local', password='Pass12345!', role='ORG_ADMIN'),
        'support': User.objects.create_user(username='p9sup', email='p9sup@test.local', password='Pass12345!', role='SUPPORT_AGENT'),
        'auditor': User.objects.create_user(username='p9aud', email='p9aud@test.local', password='Pass12345!', role='AUDITOR'),
    }
    employee = Employee.objects.create(employee_code='P9-1', full_name='Phase Nine', email='p9@example.com',
                                       status=Employee.Status.ACTIVE)
    assignment = DeviceAssignment.objects.create(
        employee=employee, device_label='P9 Device', ownership_type=DeviceAssignment.OwnershipType.COMPANY,
        status=DeviceAssignment.Status.ACTIVE, release_channel='production',
    )
    installation = DeviceInstallation.objects.create(
        assignment=assignment, public_key='p9-public', key_fingerprint='p9' * 32,
        app_package='com.trackingsystem.kavach', is_verified=True, is_active=True,
        installed_version_code=21, push_token='p9-old-push-token',
    )
    invitation = EnrollmentInvitation.objects.create(
        assignment=assignment, token_hash=hashlib.sha256(b'p9-old-token').hexdigest(), token_tail='oldtoken',
        expires_at=timezone.now() + timedelta(hours=24),
    )
    session = AssistSession.objects.create(
        installation=installation, requested_by=users['support'], status=AssistSession.Status.ACTIVE,
        requested_mode=AssistSession.Mode.VIEW_ONLY, active_mode=AssistSession.Mode.VIEW_ONLY,
        reason='P9 pilot verification', consent_at=timezone.now(), consent_version='1.0',
        started_at=timezone.now(), expires_at=timezone.now() + timedelta(minutes=10),
        provider='mock-signaling', provider_room='p9-room',
    )
    return {'users': users, 'employee': employee, 'assignment': assignment,
            'installation': installation, 'invitation': invitation, 'session': session}


def staff_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def reenrol_body(env, **overrides):
    body = {'assignment': str(env['assignment'].id), 'reason': 'Device lost during pilot',
            'confirm': True, 'confirmation_text': 'RE-ENROL'}
    body.update(overrides)
    return body


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_readiness_is_rbac_scoped_and_never_returns_secrets(pilot_env):
    assert APIClient().get('/api/v1/admin/pilot/readiness/').status_code == 401
    response = staff_client(pilot_env['users']['auditor']).get('/api/v1/admin/pilot/readiness/')
    assert response.status_code == 200
    payload = json.dumps(response.data)
    assert response.data['overall'] in ('PASS', 'WARN', 'FAIL')
    assert response.data['mock_pilot_ready'] is True, response.data['checks']
    assert response.data['real_vendor_ready'] is False
    assert response.data['policies']['recording_enabled'] is False
    assert response.data['policies']['capture_enabled'] is False
    assert response.data['providers']['mdm']['real_actions'] is False
    assert response.data['providers']['remote_assist']['real_media'] is False
    assert settings.SECRET_KEY not in payload
    assert 'p9-old-push-token' not in payload
    assert 'p9-old-token' not in payload


@pytest.mark.django_db
def test_roles_page_returns_real_counts_without_user_identities(pilot_env):
    assert staff_client(pilot_env['users']['support']).get('/api/v1/admin/pilot/roles/').status_code == 200
    response = staff_client(pilot_env['users']['auditor']).get('/api/v1/admin/pilot/roles/')
    assert response.status_code == 200
    assert response.data['total_users'] == 4
    assert {r['role'] for r in response.data['roles']} == {
        'SUPER_ADMIN', 'ORG_ADMIN', 'SUPPORT_AGENT', 'AUDITOR'}
    assert response.data['current_user']['role'] == 'AUDITOR'
    assert all('email' not in role for role in response.data['roles'])
    assert next(r for r in response.data['roles'] if r['role'] == 'ORG_ADMIN')['can_reenrol'] is False


@pytest.mark.django_db
def test_audit_csv_export_is_read_only_role_scoped_and_audited(pilot_env):
    assert staff_client(pilot_env['users']['support']).get('/api/v1/admin/audit-logs/export/').status_code == 403
    response = staff_client(pilot_env['users']['auditor']).get('/api/v1/admin/audit-logs/export/')
    assert response.status_code == 200
    assert response['Content-Type'].startswith('text/csv')
    assert response['Cache-Control'] == 'no-store'
    assert 'id,created_at,actor_email,action,object_type,object_id,metadata,ip' in response.content.decode()
    assert AuditLog.objects.filter(action='AUDIT_EXPORTED').exists()


@pytest.mark.django_db
def test_reenrol_requires_super_admin_and_explicit_confirmation(pilot_env):
    url = f"/api/v1/admin/pilot/assignments/{pilot_env['assignment'].id}/reenrol/"
    assert staff_client(pilot_env['users']['oa']).post(url, reenrol_body(pilot_env), format='json').status_code == 403
    assert staff_client(pilot_env['users']['sa']).post(
        url, reenrol_body(pilot_env, confirm=False), format='json').status_code == 400
    assert staff_client(pilot_env['users']['sa']).post(
        url, reenrol_body(pilot_env, confirmation_text='RESET'), format='json').status_code == 400
    assert staff_client(pilot_env['users']['sa']).post(
        url, reenrol_body(pilot_env, reason='short'), format='json').status_code == 400
    assert DeviceInstallation.objects.get(id=pilot_env['installation'].id).is_active is True


@pytest.mark.django_db
def test_reenrol_revokes_credentials_stops_sessions_and_writes_evidence(pilot_env):
    url = f"/api/v1/admin/pilot/assignments/{pilot_env['assignment'].id}/reenrol/"
    response = staff_client(pilot_env['users']['sa']).post(url, reenrol_body(pilot_env), format='json')
    assert response.status_code == 200
    assert response.data['raw_token_once'] and response.data['summary']['revoked_installations'] == 1
    assert response.data['summary']['stopped_sessions'] == 1

    installation = DeviceInstallation.objects.get(id=pilot_env['installation'].id)
    assert installation.is_active is False and installation.is_verified is False
    assert installation.push_token is None
    assignment = DeviceAssignment.objects.get(id=pilot_env['assignment'].id)
    assert assignment.status == DeviceAssignment.Status.PENDING and assignment.requires_admin_approval is True
    assert Employee.objects.get(id=pilot_env['employee'].id).status == Employee.Status.ACTIVE
    assert EnrollmentInvitation.objects.get(id=pilot_env['invitation'].id).revoked_at is not None
    new_invitation = EnrollmentInvitation.objects.get(token_tail=response.data['raw_token_once'][-8:])
    assert new_invitation.token_hash == hashlib.sha256(response.data['raw_token_once'].encode()).hexdigest()

    session = AssistSession.objects.get(id=pilot_env['session'].id)
    assert session.status == AssistSession.Status.STOPPED and session.stopped_by_id == pilot_env['users']['sa'].id
    assert AssistEvent.objects.filter(session=session, event_type=AssistEvent.EventType.STOPPED).exists()
    assert InstallationEvent.objects.filter(assignment=assignment,
                                            event_type=InstallationEvent.EventType.CREDENTIALS_REVOKED).exists()
    assert InstallationEvent.objects.filter(assignment=assignment,
                                            event_type=InstallationEvent.EventType.RE_ENROLLED).exists()
    assert AuditLog.objects.filter(action='RE_ENROL_COMPLETED', object_id=str(assignment.id)).exists()
    audit_payload = json.dumps(list(AuditLog.objects.values('metadata')))
    assert response.data['raw_token_once'] not in audit_payload
    assert 'p9-old-push-token' not in audit_payload


@pytest.mark.django_db
def test_reenrol_rejects_non_active_and_revoked_assignments(pilot_env):
    url = f"/api/v1/admin/pilot/assignments/{pilot_env['assignment'].id}/reenrol/"
    pilot_env['assignment'].status = DeviceAssignment.Status.VERIFIED
    pilot_env['assignment'].save(update_fields=['status'])
    assert staff_client(pilot_env['users']['sa']).post(url, reenrol_body(pilot_env), format='json').status_code == 400
    pilot_env['assignment'].status = DeviceAssignment.Status.REVOKED
    pilot_env['assignment'].save(update_fields=['status'])
    assert staff_client(pilot_env['users']['sa']).post(url, reenrol_body(pilot_env), format='json').status_code == 400


@override_settings(
    DEBUG=False,
    SECRET_KEY='dev-insecure-change-me',
    ALLOWED_HOSTS=['*'],
    CORS_ALLOWED_ORIGINS=['*'],
    SECURE_SSL_REDIRECT=False,
    SECURE_HSTS_SECONDS=0,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    MDM_PROVIDER='amapi',
    REMOTE_ASSIST_PROVIDER='livekit',
    PUSH_BACKEND='fcm',
    STORAGE_BACKEND='s3',
    SITE_BASE_URL='http://admin.example.com',
    FRONTEND_BASE_URL='http://admin.example.com',
)
def test_production_checks_fail_closed_on_insecure_config():
    safe_db = {**settings.DATABASES['default'], 'PASSWORD': ''}
    with override_settings(DATABASES={**settings.DATABASES, 'default': safe_db}):
        issues = check_production_configuration(None)
    errors = {issue.id for issue in issues if isinstance(issue, Error)}
    assert {'pilot.E001', 'pilot.E002', 'pilot.E003', 'pilot.E004', 'pilot.E005',
            'pilot.E006', 'pilot.E007', 'pilot.E008', 'pilot.E009', 'pilot.E010', 'pilot.E011'} <= errors


@override_settings(
    DEBUG=False,
    SECRET_KEY='a-unique-random-secret-key-of-at-least-32-chars',
    ALLOWED_HOSTS=['admin.example.com'],
    CORS_ALLOWED_ORIGINS=['https://admin.example.com'],
    SECURE_SSL_REDIRECT=True,
    SECURE_HSTS_SECONDS=31536000,
    SESSION_COOKIE_SECURE=True,
    CSRF_COOKIE_SECURE=True,
    MDM_PROVIDER='mock',
    REMOTE_ASSIST_PROVIDER='mock',
    PUSH_BACKEND='log',
    STORAGE_BACKEND='local',
    SITE_BASE_URL='https://api.example.com',
    FRONTEND_BASE_URL='https://admin.example.com',
)
def test_production_checks_have_no_errors_with_safe_config():
    safe_db = {**settings.DATABASES['default'], 'PASSWORD': 'configured-outside-repo'}
    with override_settings(DATABASES={**settings.DATABASES, 'default': safe_db}):
        issues = check_production_configuration(None)
    assert not [issue for issue in issues if isinstance(issue, Error)]
