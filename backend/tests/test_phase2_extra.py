import io, zipfile
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
import pytest
from apps.audit_logs.models import AuditLog
User=get_user_model()

def mk_apk():
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        z.writestr('AndroidManifest.xml','<manifest/>')
        z.writestr('classes.dex','dex')
    b.seek(0); b.name='a.apk'; return b

@pytest.fixture
def org(db): return User.objects.create_user(username='orgx', email='orgx@test.local', password='Pass12345!', role='ORG_ADMIN')

@pytest.mark.django_db
def test_duplicate_version_code_rejected(org, monkeypatch, tmp_path, settings):
    from apps.app_releases import views
    settings.PRIVATE_MEDIA_ROOT = tmp_path
    monkeypatch.setattr(views, 'validate_apk', lambda f, expected_package=None: {'package_name':'com.trackingsystem.kavach','version_code':201,'version_name':'2.0.1','signing_cert_sha256':'','sha256':'c'*64,'file_size':10})
    c=APIClient(); c.force_authenticate(org)
    r1=c.post('/api/v1/admin/releases/', {'file':mk_apk(),'channel':'production'}, format='multipart')
    assert r1.status_code==201, r1.content
    r2=c.post('/api/v1/admin/releases/', {'file':mk_apk(),'channel':'production'}, format='multipart')
    assert r2.status_code==400

@pytest.mark.django_db
def test_wrong_package_rejected(org, monkeypatch):
    from apps.app_releases import views
    monkeypatch.setattr(views, 'validate_apk', lambda f, expected_package=None: (_ for _ in ()).throw(views.ApkValidationError('Package mismatch')))
    c=APIClient(); c.force_authenticate(org)
    r=c.post('/api/v1/admin/releases/', {'file':mk_apk(),'channel':'staging'}, format='multipart')
    assert r.status_code==400

@pytest.mark.django_db
def test_release_role_403(db):
    sup=User.objects.create_user(username='supx', email='supx@test.local', password='Pass12345!', role='SUPPORT_AGENT')
    c=APIClient(); c.force_authenticate(sup)
    r=c.post('/api/v1/admin/releases/', {'file':mk_apk(),'channel':'development'}, format='multipart')
    assert r.status_code==403

@pytest.mark.django_db
def test_publish_audit(org, monkeypatch, tmp_path, settings):
    from apps.app_releases import views
    settings.PRIVATE_MEDIA_ROOT = tmp_path
    monkeypatch.setattr(views, 'validate_apk', lambda f, expected_package=None: {'package_name':'com.trackingsystem.kavach','version_code':301,'version_name':'3.0.1','signing_cert_sha256':'','sha256':'d'*64,'file_size':10})
    c=APIClient(); c.force_authenticate(org)
    r=c.post('/api/v1/admin/releases/', {'file':mk_apk(),'channel':'staging'}, format='multipart')
    assert r.status_code==201, r.content
    rid=r.data['id']
    p=c.post(f'/api/v1/admin/releases/{rid}/publish/')
    assert p.status_code==200
    assert AuditLog.objects.filter(action='RELEASE_PUBLISHED', object_id=rid).exists()
