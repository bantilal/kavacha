import hashlib, secrets
from datetime import timedelta
import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment
from apps.device_enrollment.models import EnrollmentInvitation


def mk_invite():
    U = get_user_model()
    org = U.objects.create_user(username=f'org{secrets.token_hex(4)}', password='p', role='ORG_ADMIN')
    emp = Employee.objects.create(employee_code=f'E{secrets.token_hex(3)}', full_name='Test', email=f'{secrets.token_hex(4)}@e.com')
    asg = DeviceAssignment.objects.create(employee=emp, device_label='Phone', ownership_type='BYOD', requires_admin_approval=True)
    raw = secrets.token_urlsafe(24)
    inv = EnrollmentInvitation.objects.create(
        assignment=asg,
        token_hash=hashlib.sha256(raw.encode()).hexdigest(),
        token_tail=raw[-8:],
        expires_at=timezone.now() + timedelta(hours=1),
    )
    return raw


@pytest.mark.django_db
@pytest.mark.parametrize('origin', ['http://localhost', 'https://localhost', 'capacitor://localhost'])
def test_enrollment_endpoints_allow_emulator_host_and_capacitor_origin(settings, origin):
    settings.ALLOWED_HOSTS = ['testserver', '10.0.2.2', 'localhost', '127.0.0.1']
    settings.CORS_ALLOWED_ORIGINS = ['http://localhost', 'https://localhost', 'capacitor://localhost', 'http://localhost:5173']
    c = APIClient()
    raw = mk_invite()

    # Preflight
    pre = c.options('/api/v1/enrollment/invite/validate/?token=x', HTTP_HOST='10.0.2.2:8000', HTTP_ORIGIN=origin, HTTP_ACCESS_CONTROL_REQUEST_METHOD='GET', HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type,authorization')
    assert pre.status_code in (200, 204)
    assert pre.get('Access-Control-Allow-Origin') == origin

    r = c.get('/api/v1/enrollment/invite/validate/', {'token': raw}, HTTP_HOST='10.0.2.2:8000', HTTP_ORIGIN=origin)
    assert r.status_code == 200
    assert r.get('Access-Control-Allow-Origin') == origin

    pre2 = c.options('/api/v1/enrollment/start/', data='{}', content_type='application/json', HTTP_HOST='10.0.2.2:8000', HTTP_ORIGIN=origin, HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST', HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type,authorization')
    assert pre2.status_code in (200, 204)
    assert pre2.get('Access-Control-Allow-Origin') == origin

    # invalid body but should be a normal 400, not DisallowedHost/403
    r2 = c.post('/api/v1/enrollment/start/', {'token': raw}, format='json', HTTP_HOST='10.0.2.2:8000', HTTP_ORIGIN=origin)
    assert r2.status_code == 400
    assert r2.get('Access-Control-Allow-Origin') == origin


@pytest.mark.django_db
def test_health_aliases(settings):
    settings.ALLOWED_HOSTS = ['testserver', '10.0.2.2', 'localhost']
    c = APIClient()
    a = c.get('/health/', HTTP_HOST='10.0.2.2:8000')
    b = c.get('/api/v1/health/', HTTP_HOST='10.0.2.2:8000')
    assert a.status_code == 200
    assert b.status_code == 200
    assert a.json().get('status') == 'ok'
