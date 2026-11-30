"""Phase 5: narrow work monitoring, BYOD pause, real privacy and retention flow."""
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from apps.app_releases.models import AppRelease
from apps.audit_logs.models import AuditLog
from apps.device_enrollment.device_auth import issue_device_tokens
from apps.device_enrollment.models import ConsentRecord, DeviceInstallation
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.installation_events.models import Heartbeat, InstallationEvent
from apps.monitoring.models import ApprovedWorkApp, DataRequest, ForegroundUsage, MonitoringState
from apps.monitoring.services import get_state


SCOPES = ['device_status', 'app_version', 'approved_work_apps']


@pytest.fixture(autouse=True)
def _fast_throttles(settings, monkeypatch):
    cache.clear()
    rates = {**SimpleRateThrottle.THROTTLE_RATES, 'device_event': '100/minute',
             'heartbeat': '100/minute', 'user': '1000/minute', 'anon': '1000/minute'}
    monkeypatch.setattr(SimpleRateThrottle, 'THROTTLE_RATES', rates)
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, 'DEFAULT_THROTTLE_RATES': rates}


@pytest.fixture
def work_device(db):
    admin = get_user_model().objects.create_user(username='p5admin', email='p5admin@test.local', password='Pass12345!', role='ORG_ADMIN')
    emp = Employee.objects.create(employee_code='P5-1', full_name='Phase Five', email='p5@example.com', status=Employee.Status.ACTIVE)
    asg = DeviceAssignment.objects.create(employee=emp, device_label='P5 Device', ownership_type=DeviceAssignment.OwnershipType.BYOD,
                                          status=DeviceAssignment.Status.ACTIVE, requires_admin_approval=True, release_channel='development')
    inst = DeviceInstallation.objects.create(assignment=asg, public_key='p5-public-key', key_fingerprint='p5' * 32,
                                             app_package='com.trackingsystem.kavach', is_verified=True, is_active=True,
                                             installed_version_code=10)
    ConsentRecord.objects.create(employee=emp, assignment=asg, policy_version='2.0', scope=SCOPES)
    approved = ApprovedWorkApp.objects.create(package_name='com.example.work.crm', label='Work CRM', created_by=admin)
    other = ApprovedWorkApp.objects.create(package_name='com.example.work.docs', label='Work Docs', created_by=admin)
    token = issue_device_tokens(inst)['access']
    return {'admin': admin, 'emp': emp, 'asg': asg, 'inst': inst, 'token': token,
            'approved': approved, 'other': other}


def device_client(token):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return c


def admin_client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def test_config_is_narrow_and_uses_real_consent(work_device):
    c = device_client(work_device['token'])
    r = c.get('/api/v1/devices/monitoring/config/')
    assert r.status_code == 200
    assert r.data['monitoring_enabled'] is True
    assert r.data['consent_policy_version'] == '2.0'
    assert r.data['can_pause'] is True
    assert r.data['collection'] == ['device_status', 'app_version', 'battery', 'network_type', 'approved_work_app_foreground_time']
    assert 'message_content' in r.data['forbidden'] and 'location_history' in r.data['forbidden']
    assert {a['package_name'] for a in r.data['approved_apps']} == {'com.example.work.crm', 'com.example.work.docs'}
    collected = str(r.data['collection']).lower()
    for forbidden in ('email', 'phone', 'contacts', 'photos', 'location', 'message'):
        assert forbidden not in collected


def test_config_disabled_without_required_consent(work_device):
    ConsentRecord.objects.all().delete()
    r = device_client(work_device['token']).get('/api/v1/devices/monitoring/config/')
    assert r.status_code == 200 and r.data['monitoring_enabled'] is False
    assert r.data['consent_active'] is False and r.data['approved_apps'] == []
    assert 'consent' in r.data['reason'].lower()


@pytest.mark.django_db
def test_byod_pause_resume_is_employee_controlled_and_audited(work_device):
    c = device_client(work_device['token'])
    p = c.post('/api/v1/devices/monitoring/pause/', {'paused': True, 'duration_minutes': 30, 'reason': 'Personal time'}, format='json')
    assert p.status_code == 200 and p.data['paused'] is True
    assert p.data['pause_until'] > timezone.now()
    assert c.get('/api/v1/devices/monitoring/config/').data['monitoring_enabled'] is False
    assert AuditLog.objects.filter(action='MONITORING_PAUSED_BY_EMPLOYEE', object_id=str(work_device['inst'].id)).exists()
    assert InstallationEvent.objects.filter(event_type=InstallationEvent.EventType.MONITORING_PAUSED).exists()
    r = c.post('/api/v1/devices/monitoring/pause/', {'paused': False}, format='json')
    assert r.status_code == 200 and r.data['monitoring_enabled'] is True
    assert AuditLog.objects.filter(action='MONITORING_RESUMED_BY_EMPLOYEE').exists()


@pytest.mark.django_db
def test_company_device_cannot_be_paused_by_device(work_device):
    work_device['asg'].ownership_type = DeviceAssignment.OwnershipType.COMPANY
    work_device['asg'].save(update_fields=['ownership_type'])
    r = device_client(work_device['token']).post('/api/v1/devices/monitoring/pause/', {'paused': True}, format='json')
    assert r.status_code == 403 and 'BYOD' in r.data['detail']


@pytest.mark.django_db
def test_usage_sync_accepts_only_approved_apps_and_is_idempotent(work_device):
    today = timezone.localdate().isoformat()
    body = {'date': today, 'apps': [
        {'package_name': 'com.example.work.crm', 'foreground_seconds': 1800},
        {'package_name': 'com.personal.chat', 'foreground_seconds': 9000},
    ]}
    c = device_client(work_device['token'])
    r = c.post('/api/v1/devices/monitoring/usage/', body, format='json')
    assert r.status_code == 200 and r.data == {'status': 'RECORDED', 'date': today, 'stored': 1, 'skipped': 1}
    row = ForegroundUsage.objects.get(installation=work_device['inst'], approved_app=work_device['approved'])
    assert row.foreground_seconds == 1800 and row.usage_date.isoformat() == today
    assert not ForegroundUsage.objects.filter(approved_app__package_name='com.personal.chat').exists()
    c.post('/api/v1/devices/monitoring/usage/', body, format='json')
    assert ForegroundUsage.objects.count() == 1
    assert InstallationEvent.objects.filter(event_type=InstallationEvent.EventType.WORK_USAGE_SYNCED).count() == 2


@pytest.mark.django_db
def test_usage_sync_skipped_while_paused_and_rejects_bad_dates(work_device):
    c = device_client(work_device['token'])
    c.post('/api/v1/devices/monitoring/pause/', {'paused': True}, format='json')
    r = c.post('/api/v1/devices/monitoring/usage/', {'date': timezone.localdate().isoformat(), 'apps': []}, format='json')
    assert r.status_code == 202 and r.data['status'] == 'SKIPPED' and 'paused' in r.data['reason'].lower()
    c.post('/api/v1/devices/monitoring/pause/', {'paused': False}, format='json')
    assert c.post('/api/v1/devices/monitoring/usage/', {'date': (timezone.localdate() + timedelta(days=1)).isoformat(), 'apps': []}, format='json').status_code == 400
    assert c.post('/api/v1/devices/monitoring/usage/', {'date': 'not-a-date', 'apps': []}, format='json').status_code == 400
    assert c.post('/api/v1/devices/monitoring/usage/', {'date': timezone.localdate().isoformat(), 'apps': [1]}, format='json').status_code == 400


@pytest.mark.django_db
def test_heartbeat_still_records_allowed_fields_only(work_device):
    r = device_client(work_device['token']).post('/api/v1/devices/heartbeat/', {
        'version_code': 11, 'battery_pct': 72, 'network_type': 'wifi', 'app_state': 'FOREGROUND',
        'os_version': '14', 'device_model': 'Pixel',
    }, format='json')
    assert r.status_code == 200
    hb = Heartbeat.objects.get(installation=work_device['inst'])
    assert (hb.battery_pct, hb.network_type, hb.version_code) == (72, 'wifi', 11)


@pytest.mark.django_db
def test_admin_summary_uses_real_samples_and_no_sensitive_fields(work_device):
    now = timezone.now()
    Heartbeat.objects.create(assignment=work_device['asg'], installation=work_device['inst'], version_code=12,
                             battery_pct=55, network_type='cellular', app_state='FOREGROUND', device_model='Pixel', os_version='14')
    ForegroundUsage.objects.create(installation=work_device['inst'], approved_app=work_device['approved'],
                                   usage_date=timezone.localdate(), foreground_seconds=600)
    c = admin_client(work_device['admin'])
    r = c.get('/api/v1/admin/monitoring/summary/')
    assert r.status_code == 200
    row = next(x for x in r.data['results'] if x['installation_id'] == str(work_device['inst'].id))
    assert row['battery_pct'] == 55 and row['network_type'] == 'cellular' and row['app_version_code'] == 12
    assert row['foreground_today_seconds'] == 600 and row['consent_active'] is True
    assert row['approved_apps_today'][0]['package_name'] == 'com.example.work.crm'
    assert 'password' not in str(r.data).lower() and 'message' not in str(r.data).lower()


@pytest.mark.django_db
def test_approved_app_admin_rbac_and_delete_guard(work_device):
    c = admin_client(work_device['admin'])
    r = c.post('/api/v1/admin/monitoring/approved-apps/', {'package_name': 'com.example.work.new', 'label': 'New App'}, format='json')
    assert r.status_code == 201 and AuditLog.objects.filter(action='APPROVED_WORK_APP_CREATED').exists()
    app_id = r.data['id']
    assert c.patch(f'/api/v1/admin/monitoring/approved-apps/{app_id}/', {'is_active': False}, format='json').status_code == 200
    ForegroundUsage.objects.create(installation=work_device['inst'], approved_app=work_device['approved'],
                                   usage_date=timezone.localdate(), foreground_seconds=10)
    assert c.delete(f'/api/v1/admin/monitoring/approved-apps/{work_device["approved"].id}/').status_code == 409
    support = get_user_model().objects.create_user(username='p5sup', email='p5sup@test.local', password='Pass12345!', role='SUPPORT_AGENT')
    sc = admin_client(support)
    assert sc.get('/api/v1/admin/monitoring/approved-apps/').status_code == 200
    assert sc.post('/api/v1/admin/monitoring/approved-apps/', {'package_name': 'x', 'label': 'x'}, format='json').status_code == 403
    assert APIClient().get('/api/v1/admin/monitoring/summary/').status_code == 401


@pytest.mark.django_db
def test_export_request_returns_real_categories_and_is_audited(work_device):
    Heartbeat.objects.create(assignment=work_device['asg'], installation=work_device['inst'], version_code=12, battery_pct=40, network_type='wifi')
    ForegroundUsage.objects.create(installation=work_device['inst'], approved_app=work_device['approved'],
                                   usage_date=timezone.localdate(), foreground_seconds=900)
    c = device_client(work_device['token'])
    create = c.post('/api/v1/devices/privacy/requests/', {'request_type': 'EXPORT', 'reason': 'My copy'}, format='json')
    assert create.status_code == 201 and create.data['status'] == 'PENDING'
    assert c.get('/api/v1/devices/privacy/requests/').data['results'][0]['request_type'] == 'EXPORT'
    admin = admin_client(work_device['admin'])
    rid = create.data['id']
    assert admin.post(f'/api/v1/admin/privacy/requests/{rid}/decision/', {'decision': 'APPROVED'}, format='json').status_code == 200
    done = admin.post(f'/api/v1/admin/privacy/requests/{rid}/complete/', {}, format='json')
    assert done.status_code == 200 and done.data['status'] == 'COMPLETED'
    payload = done.data['export']
    assert payload['export_type'] == 'WORK_MONITORING_DATA'
    assert payload['categories']['battery_pct'][0]['battery_pct'] == 40
    assert payload['categories']['approved_work_app_foreground_seconds'][0]['foreground_seconds'] == 900
    assert AuditLog.objects.filter(action='PRIVACY_REQUEST_COMPLETED', object_id=rid).exists()
    assert InstallationEvent.objects.filter(event_type=InstallationEvent.EventType.PRIVACY_REQUEST_CREATED).exists()


@pytest.mark.django_db
def test_delete_request_removes_samples_but_keeps_audit_and_events(work_device):
    Heartbeat.objects.create(assignment=work_device['asg'], installation=work_device['inst'], version_code=12)
    ForegroundUsage.objects.create(installation=work_device['inst'], approved_app=work_device['approved'],
                                   usage_date=timezone.localdate(), foreground_seconds=100)
    event_count = InstallationEvent.objects.count()
    c = device_client(work_device['token'])
    req = c.post('/api/v1/devices/privacy/requests/', {'request_type': 'DELETE'}, format='json')
    admin = admin_client(work_device['admin'])
    rid = req.data['id']
    admin.post(f'/api/v1/admin/privacy/requests/{rid}/decision/', {'decision': 'APPROVED'}, format='json')
    done = admin.post(f'/api/v1/admin/privacy/requests/{rid}/complete/', {}, format='json')
    assert done.status_code == 200 and done.data['deleted']['heartbeats_deleted'] >= 1
    assert done.data['deleted']['usage_rows_deleted'] == 1
    assert Heartbeat.objects.filter(installation=work_device['inst']).count() == 0
    assert ForegroundUsage.objects.count() == 0
    assert InstallationEvent.objects.count() >= event_count
    assert AuditLog.objects.filter(action='PRIVACY_REQUEST_COMPLETED', object_id=rid).exists()


@pytest.mark.django_db
def test_retention_command_and_endpoint_are_real(work_device, capsys):
    old = timezone.localdate() - timedelta(days=200)
    ForegroundUsage.objects.create(installation=work_device['inst'], approved_app=work_device['approved'],
                                   usage_date=old, foreground_seconds=10)
    call_command('prune_monitoring_data', '--dry-run', '--days', '90')
    assert '1 usage row' in capsys.readouterr().out
    call_command('prune_monitoring_data', '--days', '90')
    assert 'Deleted 1 expired' in capsys.readouterr().out
    assert ForegroundUsage.objects.count() == 0
    assert AuditLog.objects.filter(action='MONITORING_DATA_PRUNED').exists()
    r = admin_client(work_device['admin']).get('/api/v1/admin/privacy/retention/')
    assert r.status_code == 200 and r.data['monitoring_retention_days'] == 90
    assert 'AuditLog' in r.data['append_only']
