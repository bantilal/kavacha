"""Phase 7: provider-first MDM with explicit confirmation and BYOD safety."""
import pytest
from django.contrib.auth import get_user_model

from apps.audit_logs.models import AuditLog
from apps.device_enrollment.device_auth import issue_device_tokens
from apps.device_enrollment.models import DeviceInstallation
from apps.devices.services import is_managed_device
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.installation_events.models import InstallationEvent
from apps.mdm.models import MdmCommand
from apps.mdm.providers import get_provider
from rest_framework.test import APIClient


@pytest.fixture
def mdm_env(db):
    User = get_user_model()
    admin = User.objects.create_user(username='p7admin', email='p7admin@test.local', password='Pass12345!', role='SUPER_ADMIN')
    org = User.objects.create_user(username='p7org', email='p7org@test.local', password='Pass12345!', role='ORG_ADMIN')
    support = User.objects.create_user(username='p7sup', email='p7sup@test.local', password='Pass12345!', role='SUPPORT_AGENT')
    auditor = User.objects.create_user(username='p7aud', email='p7aud@test.local', password='Pass12345!', role='AUDITOR')
    emp = Employee.objects.create(employee_code='P7-1', full_name='Phase Seven', email='p7emp@example.com', status=Employee.Status.ACTIVE)
    company = DeviceAssignment.objects.create(employee=emp, device_label='Company Phone',
        ownership_type=DeviceAssignment.OwnershipType.COMPANY, status=DeviceAssignment.Status.ACTIVE,
        release_channel='production')
    byod = DeviceAssignment.objects.create(employee=emp, device_label='Personal Phone',
        ownership_type=DeviceAssignment.OwnershipType.BYOD, status=DeviceAssignment.Status.ACTIVE,
        release_channel='development', requires_admin_approval=True)
    ci = DeviceInstallation.objects.create(assignment=company, public_key='p7-company', key_fingerprint='c7' * 32,
        app_package='com.trackingsystem.kavach', is_verified=True, is_active=True, installed_version_code=19)
    bi = DeviceInstallation.objects.create(assignment=byod, public_key='p7-byod', key_fingerprint='b7' * 32,
        app_package='com.trackingsystem.kavach', is_verified=True, is_active=True, installed_version_code=19)
    return {'admin': admin, 'org': org, 'support': support, 'auditor': auditor,
            'company': company, 'byod': byod, 'ci': ci, 'bi': bi}


def admin_client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def command_body(action='LOCK', **overrides):
    body = {'action': action, 'reason': 'Lost device reported by employee', 'confirm': True, 'confirmation_text': action}
    body.update(overrides)
    return body


def test_provider_is_mock_and_actions_are_ownership_scoped(mdm_env):
    provider = get_provider()
    assert provider.name == 'mock'
    assert provider.describe()['label'] == 'MOCK provider'
    r = admin_client(mdm_env['admin']).get('/api/v1/admin/mdm/devices/')
    assert r.status_code == 200
    assert 'MOCK provider' in r.data['provider']['label']
    rows = {x['installation_id']: x for x in r.data['results']}
    company = rows[str(mdm_env['ci'].id)]
    byod = rows[str(mdm_env['bi'].id)]
    assert set(company['available_actions']) == {'LOCK', 'WIPE', 'RESET'}
    assert byod['available_actions'] == []
    assert 'BYOD' in byod['blocked_reason']


def test_device_list_rbac(mdm_env):
    assert admin_client(mdm_env['support']).get('/api/v1/admin/mdm/devices/').status_code == 200
    assert admin_client(mdm_env['auditor']).get('/api/v1/admin/mdm/devices/').status_code == 403
    assert APIClient().get('/api/v1/admin/mdm/devices/').status_code == 401


@pytest.mark.django_db
def test_confirmation_and_reason_are_required(mdm_env):
    c = admin_client(mdm_env['admin'])
    url = f"/api/v1/admin/mdm/devices/{mdm_env['ci'].id}/commands/"
    assert c.post(url, command_body(confirm=False), format='json').status_code == 400
    assert c.post(url, command_body(confirmation_text='lock'), format='json').status_code == 400
    assert c.post(url, command_body(reason='short'), format='json').status_code == 400
    assert c.post(url, {'action': 'NONSENSE', 'reason': 'valid reason', 'confirm': True, 'confirmation_text': 'NONSENSE'}, format='json').status_code == 400
    assert MdmCommand.objects.count() == 0
    assert not AuditLog.objects.filter(action='MDM_COMMAND_ISSUED').exists()


@pytest.mark.django_db
def test_company_lock_is_audited_and_mock_only(mdm_env):
    c = admin_client(mdm_env['org'])
    url = f"/api/v1/admin/mdm/devices/{mdm_env['ci'].id}/commands/"
    r = c.post(url, command_body(), format='json')
    assert r.status_code == 201 and r.data['status'] == 'ACCEPTED' and r.data['provider'] == 'mock'
    assert 'no real device action' in r.data['detail']
    cmd = MdmCommand.objects.get(id=r.data['id'])
    assert cmd.reason == 'Lost device reported by employee' and cmd.requested_by == mdm_env['org']
    assert AuditLog.objects.filter(action='MDM_COMMAND_ISSUED', object_id=str(cmd.id)).exists()
    assert InstallationEvent.objects.filter(event_type=InstallationEvent.EventType.MDM_COMMAND_ISSUED).exists()
    assert c.get('/api/v1/admin/mdm/commands/').data['results'][0]['action'] == 'LOCK'


@pytest.mark.django_db
def test_byod_never_gets_wipe_or_full_device_lock(mdm_env):
    c = admin_client(mdm_env['admin'])
    for action in ('WIPE', 'LOCK', 'RESET'):
        url = f"/api/v1/admin/mdm/devices/{mdm_env['bi'].id}/commands/"
        r = c.post(url, command_body(action), format='json')
        assert r.status_code == 403
        assert 'BYOD' in r.data['detail']
    assert MdmCommand.objects.count() == 0
    assert not AuditLog.objects.filter(action='MDM_COMMAND_ISSUED').exists()
    assert is_managed_device(mdm_env['byod']) is False
    assert is_managed_device(mdm_env['company']) is True


@pytest.mark.django_db
def test_destructive_command_permissions_and_company_wipe(mdm_env):
    url = f"/api/v1/admin/mdm/devices/{mdm_env['ci'].id}/commands/"
    assert admin_client(mdm_env['support']).post(url, command_body('WIPE'), format='json').status_code == 403
    assert admin_client(mdm_env['auditor']).post(url, command_body('RESET'), format='json').status_code == 403
    assert admin_client(mdm_env['admin']).post(url, command_body('WIPE'), format='json').status_code == 201
    assert MdmCommand.objects.get().action == 'WIPE'


@pytest.mark.django_db
def test_company_reset_blocked_when_assignment_not_active(mdm_env):
    mdm_env['company'].status = DeviceAssignment.Status.SUSPENDED
    mdm_env['company'].save(update_fields=['status'])
    r = admin_client(mdm_env['admin']).post(
        f"/api/v1/admin/mdm/devices/{mdm_env['ci'].id}/commands/", command_body('RESET'), format='json')
    assert r.status_code == 403 and 'ACTIVE' in r.data['detail']


@pytest.mark.django_db
def test_amapi_stub_refuses_commands_without_vendor(mdm_env, settings):
    settings.MDM_PROVIDER = 'amapi'
    r = admin_client(mdm_env['admin']).get('/api/v1/admin/mdm/devices/')
    assert r.status_code == 200
    assert 'MOCK provider (AMAPI stub)' == r.data['provider']['label']
    cmd = admin_client(mdm_env['admin']).post(
        f"/api/v1/admin/mdm/devices/{mdm_env['ci'].id}/commands/", command_body('LOCK'), format='json')
    assert cmd.status_code == 502 and 'not configured' in cmd.data['detail']
    assert MdmCommand.objects.count() == 0
    assert AuditLog.objects.filter(action='MDM_COMMAND_FAILED').exists()


@pytest.mark.django_db
def test_mock_failure_is_audited_and_never_reaches_a_device(mdm_env, settings):
    settings.MDM_MOCK_FAIL_COMMANDS = True
    r = admin_client(mdm_env['admin']).post(
        f"/api/v1/admin/mdm/devices/{mdm_env['ci'].id}/commands/", command_body('WIPE'), format='json')
    assert r.status_code == 502 and r.data['status'] == 'FAILED'
    assert MdmCommand.objects.count() == 0
    assert InstallationEvent.objects.filter(event_type=InstallationEvent.EventType.MDM_COMMAND_FAILED).exists()


@pytest.mark.django_db
def test_device_status_exposes_management_scope_only(mdm_env):
    c = APIClient()
    token = issue_device_tokens(mdm_env['ci'])['access']
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    r = c.get('/api/v1/devices/status/')
    assert r.status_code == 200 and 'MOCK provider' in r.data['device_management']
    byod_token = issue_device_tokens(mdm_env['bi'])['access']
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {byod_token}')
    assert 'BYOD' in c.get('/api/v1/devices/status/').data['device_management']


@pytest.mark.django_db
def test_command_records_are_append_only(mdm_env):
    cmd = MdmCommand.objects.create(installation=mdm_env['ci'], action='LOCK', reason='test reason',
                                    provider='mock', requested_by=mdm_env['admin'])
    with pytest.raises(RuntimeError):
        cmd.save()
    with pytest.raises(RuntimeError):
        cmd.delete()
