"""Phase 6: device-authenticated in-app updates, signed metadata, audited policy."""
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import Client as DjangoClient
from rest_framework.test import APIClient

from apps.app_releases.models import AppRelease
from apps.app_releases.storage import get_storage
from apps.app_releases.update_signing import verify_metadata
from apps.audit_logs.models import AuditLog
from apps.device_enrollment.device_auth import issue_device_tokens
from apps.device_enrollment.models import DeviceInstallation
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.installation_events.models import InstallationEvent


PKG = 'com.trackingsystem.kavach'


@pytest.fixture
def update_device(db):
    admin = get_user_model().objects.create_user(username='p6admin', email='p6admin@test.local', password='Pass12345!', role='ORG_ADMIN')
    emp = Employee.objects.create(employee_code='P6-1', full_name='Phase Six', email='p6@example.com', status=Employee.Status.ACTIVE)
    asg = DeviceAssignment.objects.create(employee=emp, device_label='P6 Device', ownership_type=DeviceAssignment.OwnershipType.BYOD,
                                          status=DeviceAssignment.Status.ACTIVE, requires_admin_approval=True, release_channel='development')
    inst = DeviceInstallation.objects.create(assignment=asg, public_key='p6-public-key', key_fingerprint='p6' * 32,
                                             app_package=PKG, is_verified=True, is_active=True, installed_version_code=10)
    token = issue_device_tokens(inst)['access']
    release = AppRelease.objects.create(version_name='2.0.0', version_code=20, package_name=PKG, channel='development',
                                        storage_key=f'releases/development/android/{PKG}/20/host-app.apk',
                                        sha256='a' * 64, file_size=2048, signing_cert_sha256='b' * 64,
                                        release_notes='Phase 6 test release', status=AppRelease.Status.PUBLISHED)
    return {'admin': admin, 'emp': emp, 'asg': asg, 'inst': inst, 'token': token, 'release': release}


def device_client(token):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return c


def check(client, code=10, package=PKG):
    return client.get('/api/v1/app/updates/check/', HTTP_X_APP_VERSION_CODE=str(code), HTTP_X_APP_PACKAGE=package)


def make_key(tmp_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    private_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    public_pem = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    path = tmp_path / 'update-signing-key.pem'
    path.write_bytes(private_pem)
    return path, public_pem


@pytest.mark.django_db
def test_check_returns_short_lived_url_and_verifiable_signature(update_device, settings, tmp_path):
    path, public_pem = make_key(tmp_path)
    settings.UPDATE_SIGNING_PRIVATE_KEY = str(path)
    r = check(device_client(update_device['token']))
    assert r.status_code == 200
    assert r.data['update_available'] is True and r.data['latest_version_code'] == 20
    assert r.data['mandatory'] is False and r.data['release_notes'] == 'Phase 6 test release'
    assert r.data['metadata_signature_status'] == 'signed'
    assert verify_metadata(r.data['signed_metadata'], r.data['metadata_signature'], public_pem) is True
    params = parse_qs(urlparse(r.data['download_url']).query)
    assert set(params) == {'key', 'expires', 'sig'}
    assert 0 < int(params['expires'][0]) - int(__import__('time').time()) <= 300


@pytest.mark.django_db
def test_signature_skipped_when_no_key_configured(update_device, settings):
    settings.UPDATE_SIGNING_PRIVATE_KEY = ''
    r = check(device_client(update_device['token']))
    assert r.status_code == 200 and r.data['metadata_signature'] is None
    assert r.data['metadata_signature_status'] == 'skipped-no-key'


@pytest.mark.django_db
@pytest.mark.parametrize('status', [DeviceAssignment.Status.ADMIN_APPROVAL_PENDING,
                                    DeviceAssignment.Status.REVOKED, DeviceAssignment.Status.SUSPENDED])
def test_inactive_device_never_receives_url(update_device, status):
    update_device['asg'].status = status
    update_device['asg'].save(update_fields=['status'])
    r = check(device_client(update_device['token']))
    assert r.status_code == 403 and 'download_url' not in r.data


@pytest.mark.django_db
def test_package_mismatch_and_bad_version_header_rejected(update_device):
    c = device_client(update_device['token'])
    assert check(c, package='com.other.app').status_code == 400
    assert c.get('/api/v1/app/updates/check/', HTTP_X_APP_VERSION_CODE='abc', HTTP_X_APP_PACKAGE=PKG).status_code == 400
    assert c.get('/api/v1/app/updates/check/', HTTP_X_APP_PACKAGE=PKG).status_code == 400


@pytest.mark.django_db
def test_mandatory_from_flag_and_minimum_version(update_device):
    c = device_client(update_device['token'])
    update_device['release'].is_mandatory = True
    update_device['release'].save(update_fields=['is_mandatory'])
    assert check(c).data['mandatory'] is True
    update_device['release'].is_mandatory = False
    update_device['release'].minimum_supported_version = 25
    update_device['release'].save(update_fields=['is_mandatory', 'minimum_supported_version'])
    assert check(c).data['mandatory'] is True


@pytest.mark.django_db
def test_no_published_release_means_no_url(update_device):
    update_device['release'].status = AppRelease.Status.ROLLED_BACK
    update_device['release'].save(update_fields=['status'])
    r = check(device_client(update_device['token']))
    assert r.status_code == 200 and r.data['update_available'] is False
    assert r.data['download_url'] is None and r.data['latest_version_code'] is None


@pytest.mark.django_db
def test_up_to_date_device_gets_no_url(update_device):
    r = check(device_client(update_device['token']), code=20)
    assert r.status_code == 200 and r.data['update_available'] is False and r.data['download_url'] is None


@pytest.mark.django_db
def test_download_reauthorises_records_event_and_signature_cannot_be_tampered(update_device, settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / 'private_media'
    get_storage().save(update_device['release'].storage_key, ContentFile(b'fake-apk'))
    c = device_client(update_device['token'])
    r = c.get('/api/v1/app/updates/download/', HTTP_X_APP_VERSION_CODE='10', HTTP_X_APP_PACKAGE=PKG)
    assert r.status_code == 302 and r['Cache-Control'] == 'no-store'
    event = InstallationEvent.objects.get(assignment=update_device['asg'], event_type=InstallationEvent.EventType.DOWNLOAD_AUTHORIZED)
    assert event.metadata['source'] == 'in_app_update' and event.metadata['version_code'] == '20'

    signed = check(c).data['download_url']
    parsed = urlparse(signed)
    params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
    assert DjangoClient().get(parsed.path, params).status_code == 200
    assert DjangoClient().get(parsed.path, {**params, 'sig': '0' * 64}).status_code == 404


@pytest.mark.django_db
def test_post_download_returns_json_url_and_records_event(update_device, settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / 'private_media'
    get_storage().save(update_device['release'].storage_key, ContentFile(b'fake-apk'))
    c = device_client(update_device['token'])
    r = c.post('/api/v1/app/updates/download/', {}, HTTP_X_APP_VERSION_CODE='10', HTTP_X_APP_PACKAGE=PKG)
    assert r.status_code == 200 and r.data['expires_in'] == 300
    assert r.data['sha256'] == 'a' * 64 and r.data['version_code'] == 20
    assert r.data['download_url'].startswith('http')
    assert InstallationEvent.objects.filter(assignment=update_device['asg'],
                                            event_type=InstallationEvent.EventType.DOWNLOAD_AUTHORIZED,
                                            metadata__source='in_app_update').exists()


@pytest.mark.django_db
def test_admin_status_is_real_and_policy_toggle_is_audited(update_device):
    admin = APIClient()
    admin.force_authenticate(user=update_device['admin'])
    r = admin.get('/api/v1/admin/updates/status/')
    assert r.status_code == 200
    row = next(row for row in r.data['results'] if row['installation_id'] == str(update_device['inst'].id))
    assert row['update_available'] is True and row['update_status'] == 'Update available'
    assert row['latest_version_code'] == 20

    p = admin.post(f"/api/v1/admin/releases/{update_device['release'].id}/update_policy/",
                   {'is_mandatory': True, 'minimum_supported_version': 12}, format='json')
    assert p.status_code == 200 and p.data['is_mandatory'] is True
    assert AuditLog.objects.filter(action='RELEASE_UPDATE_POLICY_CHANGED', object_id=str(update_device['release'].id)).exists()
    assert check(device_client(update_device['token'])).data['mandatory'] is True


@pytest.mark.django_db
def test_update_status_rbac_read_only_staff_only(update_device):
    support = get_user_model().objects.create_user(username='p6support', email='p6support@test.local', password='Pass12345!', role='SUPPORT_AGENT')
    auditor = get_user_model().objects.create_user(username='p6auditor', email='p6auditor@test.local', password='Pass12345!', role='AUDITOR')
    support_client = APIClient()
    support_client.force_authenticate(user=support)
    assert support_client.get('/api/v1/admin/updates/status/').status_code == 200  # read-only staff
    auditor_client = APIClient()
    auditor_client.force_authenticate(user=auditor)
    assert auditor_client.get('/api/v1/admin/updates/status/').status_code == 403
    assert APIClient().get('/api/v1/admin/updates/status/').status_code == 401
