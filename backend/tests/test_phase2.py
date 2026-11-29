import io, zipfile, hashlib, json
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
import pytest
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment
from apps.app_releases.models import AppRelease
from apps.device_enrollment.models import EnrollmentInvitation
from apps.installation_events.models import InstallationEvent
from apps.audit_logs.models import AuditLog

User = get_user_model()

@pytest.fixture
def org(db):
    return User.objects.create_user(username='org2', email='org2@test.local', password='Pass12345!', role='ORG_ADMIN')

@pytest.fixture
def support(db):
    return User.objects.create_user(username='sup2', email='sup2@test.local', password='Pass12345!', role='SUPPORT_AGENT')

@pytest.fixture
def emp(db, org):
    return Employee.objects.create(employee_code='E2', full_name='Aarav Test', email='a@t.local', phone='+919999999990', team='Eng', status='ACTIVE', created_by=org)

@pytest.fixture
def asg(db, emp, org):
    return DeviceAssignment.objects.create(employee=emp, ownership_type='COMPANY', device_label='A Phone', release_channel='development', created_by=org)


def make_apk_bytes(package='com.trackingsystem.kavach', version_code=1, version_name='1.0.0'):
    # Minimal fake APK (zip with AndroidManifest.xml). Validation will use aapt2 if present; to be robust in tests,
    # monkeypatch validation in tests that need success. This helper is for hashing/structure.
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('AndroidManifest.xml', '<manifest/>')
        z.writestr('classes.dex', 'dex')
    buf.seek(0)
    return buf.get_bytes()


@pytest.mark.django_db
def test_token_not_stored_raw(org, asg):
    c=APIClient(); c.force_authenticate(org)
    r=c.post('/api/v1/admin/enrollment-invitations/', {'assignment':str(asg.id),'expires_in_hours':72}, format='json')
    assert r.status_code==201
    raw=r.data['raw_token_once']
    inv=EnrollmentInvitation.objects.get(id=r.data['id'])
    assert inv.token_hash != raw
    assert len(inv.token_hash)==64
    assert raw[-8:] == inv.token_tail


@pytest.mark.django_db
def test_expired_revoked_unknown_token_refused(org, asg):
    c=APIClient(); c.force_authenticate(org)
    r=c.post('/api/v1/admin/enrollment-invitations/', {'assignment':str(asg.id),'expires_in_hours':72}, format='json')
    raw=r.data['raw_token_once']; iid=r.data['id']
    anon=APIClient()
    # unknown
    bad=anon.get('/api/v1/enrollment/invite/validate/?token=badtoken')
    assert bad.status_code==404 and bad.data['detail']=='Invalid or expired invitation.'
    # revoke
    c.post(f'/api/v1/admin/enrollment-invitations/{iid}/revoke/')
    rev=anon.get(f'/api/v1/enrollment/invite/validate/?token={raw}')
    assert rev.status_code==404
    # expired
    inv=EnrollmentInvitation.objects.get(id=iid)
    inv.revoked_at=None; inv.redeemed_at=None; inv.expires_at=timezone.now()-timedelta(minutes=1); inv.save()
    exp=anon.get(f'/api/v1/enrollment/invite/validate/?token={raw}')
    assert exp.status_code==404


@pytest.mark.django_db
def test_invitation_audit_and_events(org, asg):
    c=APIClient(); c.force_authenticate(org)
    r=c.post('/api/v1/admin/enrollment-invitations/', {'assignment':str(asg.id),'expires_in_hours':72}, format='json')
    assert r.status_code==201
    assert AuditLog.objects.filter(action='INVITATION_CREATED', object_id=r.data['id']).exists()
    assert InstallationEvent.objects.filter(event_type='INVITATION_CREATED', assignment=asg).exists()


@pytest.mark.django_db
def test_role_403_support_cannot_create(org, support, asg):
    c=APIClient(); c.force_authenticate(support)
    r=c.post('/api/v1/admin/enrollment-invitations/', {'assignment':str(asg.id),'expires_in_hours':72}, format='json')
    assert r.status_code==403


@pytest.mark.django_db
def test_publish_only_one_per_channel(org, db, settings):
    c=APIClient(); c.force_authenticate(org)
    # create releases directly
    r1=AppRelease.objects.create(version_name='1',version_code=1,package_name='com.trackingsystem.kavach',platform='android',channel='development',storage_key='k1',sha256='a'*64,file_size=1,status='PUBLISHED',created_by=org,published_at=timezone.now())
    r2=AppRelease.objects.create(version_name='2',version_code=2,package_name='com.trackingsystem.kavach',platform='android',channel='development',storage_key='k2',sha256='b'*64,file_size=1,status='DRAFT',created_by=org)
    r=c.post(f'/api/v1/admin/releases/{r2.id}/publish/')
    assert r.status_code==200
    r1.refresh_from_db(); r2.refresh_from_db()
    assert r1.status=='ROLLED_BACK'
    assert r2.status=='PUBLISHED'


@pytest.mark.django_db
def test_signed_url_tamper_and_expiry(settings, tmp_path):
    from apps.app_releases.storage import LocalPrivateStorage, verify_signature
    settings.PRIVATE_MEDIA_ROOT = tmp_path
    settings.SITE_BASE_URL = 'http://127.0.0.1:8000'
    st=LocalPrivateStorage()
    f=io.BytesIO(b'apkdata'); f.chunks=lambda: [b'apkdata']
    st.save('releases/dev/android/com.t/1/app.apk', f)
    url=st.signed_download_url('releases/dev/android/com.t/1/app.apk', ttl=5)
    from urllib.parse import urlparse, parse_qs
    qs=parse_qs(urlparse(url).query)
    key=qs['key'][0]; exp=qs['expires'][0]; sig=qs['sig'][0]
    assert verify_signature(key, exp, sig) is True
    assert verify_signature(key, exp, '0'*64) is False
    assert verify_signature(key, str(int(exp)-9999), sig) is False
