import logging
from datetime import timedelta

import pytest
from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from apps.device_enrollment.device_auth import issue_device_tokens
from apps.device_enrollment.models import ConsentRecord
from apps.device_enrollment.models import DeviceInstallation, EnrollmentInvitation
from apps.device_enrollment.services import hash_token
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.installation_events.models import Heartbeat, InstallationEvent
from apps.installation_events.services import compute_status, purge_old_heartbeats
from apps.security.models import SecurityAlert
from apps.security.services import create_alert


@pytest.fixture(autouse=True)
def _fast_throttles(settings, monkeypatch):
    cache.clear()
    # DRF binds THROTTLE_RATES at import time; patch the class so the rate is
    # independent of test/URLconf import order.
    rates = {
        **SimpleRateThrottle.THROTTLE_RATES,
        'device_event': '2/minute',
        'heartbeat': '2/minute',
        'user': '1000/minute',
        'anon': '1000/minute',
    }
    monkeypatch.setattr(SimpleRateThrottle, 'THROTTLE_RATES', rates)
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, 'DEFAULT_THROTTLE_RATES': rates}


@pytest.fixture
def enrolled(db):
    admin = get_user_model().objects.create_user(username='p4admin', password='Pass12345!', role='ORG_ADMIN')
    emp = Employee.objects.create(employee_code='P4-1', full_name='Phase Four', email='p4@example.com', status=Employee.Status.ACTIVE)
    asg = DeviceAssignment.objects.create(employee=emp, device_label='P4 Device', ownership_type=DeviceAssignment.OwnershipType.BYOD,
                                          status=DeviceAssignment.Status.ACTIVE, requires_admin_approval=True, release_channel='development')
    inst = DeviceInstallation.objects.create(assignment=asg, public_key='p4-public-key', key_fingerprint='p4' * 32,
                                             app_package='com.trackingsystem.kavach', is_verified=True, is_active=True,
                                             installed_version_code=10)
    # Phase 5: work-scope telemetry requires the same consent the enrollment screen accepts.
    ConsentRecord.objects.create(employee=emp, assignment=asg, policy_version='1.0',
                                 scope=['device_status', 'app_version', 'approved_work_apps'])
    token = issue_device_tokens(inst)['access']
    return {'admin': admin, 'emp': emp, 'asg': asg, 'inst': inst, 'token': token}


def device_client(token):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return c


@pytest.mark.django_db
def test_device_cannot_report_verified_or_active(enrolled):
    c = device_client(enrolled['token'])
    for event_type in ('VERIFIED', 'ACTIVE'):
        r = c.post('/api/v1/devices/events/', {'event_type': event_type, 'metadata': {}}, format='json')
        assert r.status_code == 400
        assert 'cannot report' in r.data['detail']
    enrolled['asg'].refresh_from_db()
    assert enrolled['asg'].status == DeviceAssignment.Status.ACTIVE


@pytest.mark.django_db
def test_device_status_exposes_only_non_sensitive_home_fields(enrolled):
    c = device_client(enrolled['token'])
    r = c.get('/api/v1/devices/status/')
    assert r.status_code == 200
    data = r.data
    assert data['employee_first_name'] == 'Phase' and data['organization'] == 'Kavach'
    assert data['installed_version_code'] == 10 and data['is_offline'] is False
    assert data['update_available'] is False and data['last_sync_at'] is not None
    assert not any(k in data for k in ('email', 'phone', 'files', 'contacts'))


@pytest.mark.django_db
def test_status_engine_never_installs_from_download_alone(enrolled):
    asg = enrolled['asg']
    InstallationEvent.objects.create(assignment=asg, event_type=InstallationEvent.EventType.DOWNLOAD_AUTHORIZED, metadata={})
    stage = compute_status(asg)['stage']
    assert stage == 'ACTIVE'  # status is derived from server-side approval, not download events

    pending = DeviceAssignment.objects.create(employee=enrolled['emp'], device_label='Fresh', ownership_type=DeviceAssignment.OwnershipType.BYOD,
                                              status=DeviceAssignment.Status.PENDING)
    inv = EnrollmentInvitation.objects.create(assignment=pending, token_hash=hash_token('p4-invite'), token_tail='invite', expires_at=timezone.now() + timedelta(hours=1))
    inv.link_opened_at = timezone.now()
    inv.save(update_fields=['link_opened_at'])
    InstallationEvent.objects.create(assignment=pending, event_type=InstallationEvent.EventType.LINK_OPENED, metadata={})
    assert compute_status(pending)['stage'] == 'LINK_OPENED'
    InstallationEvent.objects.create(assignment=pending, event_type=InstallationEvent.EventType.DOWNLOAD_AUTHORIZED, metadata={})
    assert compute_status(pending)['stage'] == 'DOWNLOADED'
    InstallationEvent.objects.create(assignment=pending, event_type=InstallationEvent.EventType.DOWNLOAD_COMPLETED, metadata={})
    assert compute_status(pending)['stage'] == 'INSTALLED_PENDING_LAUNCH'
    assert compute_status(pending)['badge'] == 'Installed - awaiting first launch'


@pytest.mark.django_db
def test_device_event_rate_limit_per_installation(enrolled):
    c = device_client(enrolled['token'])
    payload = {'event_type': 'APP_OPENED', 'metadata': {}}
    assert c.post('/api/v1/devices/events/', payload, format='json').status_code == 201
    assert c.post('/api/v1/devices/events/', payload, format='json').status_code == 201
    assert c.post('/api/v1/devices/events/', payload, format='json').status_code == 429


@pytest.mark.django_db
def test_heartbeat_updates_last_seen_and_clears_offline(enrolled):
    asg = enrolled['asg']
    asg.is_offline = True
    asg.offline_since = timezone.now() - timedelta(hours=2)
    asg.save(update_fields=['is_offline', 'offline_since'])
    c = device_client(enrolled['token'])
    r = c.post('/api/v1/devices/heartbeat/', {'version_code': 11, 'os_version': '14', 'device_model': 'Pixel',
                                              'battery_pct': 80, 'network_type': 'wifi', 'app_state': 'FOREGROUND'}, format='json')
    assert r.status_code == 200
    assert 'server_time' in r.data
    hb = Heartbeat.objects.get(assignment=asg)
    assert hb.device_model == 'Pixel' and hb.battery_pct == 80
    asg.refresh_from_db()
    assert asg.is_offline is False and asg.offline_since is None
    enrolled['inst'].refresh_from_db()
    assert enrolled['inst'].last_seen_at is not None


@pytest.mark.django_db
def test_check_offline_devices_marks_offline_and_raises_low_alert(enrolled):
    hb = Heartbeat.objects.create(assignment=enrolled['asg'], installation=enrolled['inst'])
    Heartbeat.objects.filter(pk=hb.pk).update(recorded_at=timezone.now() - timedelta(hours=30))
    call_command('check_offline_devices', hours=24)
    enrolled['asg'].refresh_from_db()
    assert enrolled['asg'].is_offline is True
    assert SecurityAlert.objects.filter(assignment=enrolled['asg'], alert_type='DEVICE_OFFLINE', severity='LOW').exists()
    assert compute_status(enrolled['asg'])['badge'] == 'Offline'
    call_command('check_offline_devices', hours=24)
    assert SecurityAlert.objects.filter(assignment=enrolled['asg'], alert_type='DEVICE_OFFLINE').count() == 1


@pytest.mark.django_db
def test_alert_dedup_within_window(enrolled):
    first, created1 = create_alert(alert_type=SecurityAlert.AlertType.WRONG_DEVICE, assignment=enrolled['asg'], details={'reason': 'x'})
    second, created2 = create_alert(alert_type=SecurityAlert.AlertType.WRONG_DEVICE, assignment=enrolled['asg'], details={'reason': 'x'})
    assert created1 is True and created2 is False and first.id == second.id
    assert SecurityAlert.objects.filter(alert_type='WRONG_DEVICE').count() == 1


@pytest.mark.django_db
def test_retention_helper_deletes_old_heartbeats(enrolled):
    old = Heartbeat.objects.create(assignment=enrolled['asg'])
    fresh = Heartbeat.objects.create(assignment=enrolled['asg'])
    Heartbeat.objects.filter(pk=old.pk).update(recorded_at=timezone.now() - timedelta(days=100))
    assert purge_old_heartbeats(days=90) == 1
    assert not Heartbeat.objects.filter(pk=old.pk).exists()
    assert Heartbeat.objects.filter(pk=fresh.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_websocket_rejects_bad_token_and_accepts_admin():
    from channels.routing import URLRouter
    from channels.testing import WebsocketCommunicator
    from apps.security.routing import websocket_urlpatterns

    app = URLRouter(websocket_urlpatterns)
    admin = get_user_model().objects.create_user(username='p4ws', password='Pass12345!', role='ORG_ADMIN')
    good = str(RefreshToken.for_user(admin).access_token)

    async def connect(path):
        communicator = WebsocketCommunicator(app, path)
        connected, _ = await communicator.connect()
        await communicator.disconnect()
        return connected

    async def connect_all():
        return (
            await connect('/ws/admin/notifications/?token=not-a-jwt'),
            await connect('/ws/admin/notifications/'),
            await connect(f'/ws/admin/notifications/?token={good}'),
        )

    bad, missing, good_connected = async_to_sync(connect_all)()
    assert bad is False
    assert missing is False  # missing token rejected
    assert good_connected is True


@pytest.mark.django_db(transaction=True)
def test_websocket_first_message_auth_broadcasts_alert_without_logging_token(enrolled, caplog):
    from channels.routing import URLRouter
    from channels.testing import WebsocketCommunicator
    from apps.security.routing import websocket_urlpatterns

    from channels.db import database_sync_to_async

    app = URLRouter(websocket_urlpatterns)
    good = str(RefreshToken.for_user(enrolled['admin']).access_token)

    async def run():
        comm = WebsocketCommunicator(app, '/ws/admin/notifications/?auth=first')
        connected, _ = await comm.connect()
        assert connected is True
        assert await comm.receive_json_from() == {'type': 'auth_required'}
        await comm.send_json_to({'type': 'auth', 'token': good})
        assert await comm.receive_json_from() == {'type': 'connected'}
        await database_sync_to_async(create_alert)(
            alert_type=SecurityAlert.AlertType.WRONG_DEVICE,
            assignment=enrolled['asg'], details={'reason': 'ws-test'})
        msg = await comm.receive_json_from(timeout=3)
        assert msg['type'] == 'alert'
        assert msg['alert']['alert_type'] == 'WRONG_DEVICE'
        await comm.disconnect()

    with caplog.at_level(logging.DEBUG, logger='apps.security'):
        async_to_sync(run)()
    assert good not in caplog.text  # our code never logs the JWT


@pytest.mark.django_db
def test_asgi_http_still_serves_api():
    from channels.testing import HttpCommunicator
    from config.asgi import application

    communicator = HttpCommunicator(application, 'GET', '/api/v1/health/',
                                    headers=[(b'host', b'testserver')])
    response = async_to_sync(communicator.get_response)()
    assert response['status'] == 200
    assert b'"ok"' in response['body']


@pytest.mark.django_db
def test_admin_endpoints_return_real_counts(enrolled):
    admin = enrolled['admin']
    client = APIClient()
    client.force_authenticate(user=admin)
    InstallationEvent.objects.create(assignment=enrolled['asg'], event_type=InstallationEvent.EventType.DOWNLOAD_AUTHORIZED, metadata={})
    dist = client.get('/api/v1/admin/distribution/')
    assert dist.status_code == 200
    row = next(r for r in dist.data['results'] if r['assignment_id'] == str(enrolled['asg'].id))
    assert row['downloaded'] is True and row['badge'] == 'Active'
    timeline = client.get(f"/api/v1/admin/device-assignments/{enrolled['asg'].id}/timeline/")
    assert timeline.status_code == 200 and 'events' in timeline.data
    summary = client.get('/api/v1/admin/dashboard/summary/')
    assert summary.status_code == 200 and summary.data['alerts'] >= 0 and 'funnel' in summary.data
