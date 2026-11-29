import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.audit_logs.models import AuditLog
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment

User = get_user_model()

@pytest.mark.django_db
def test_login_success(api_client, org_admin):
    r = api_client.post('/api/v1/auth/login/', {'email': 'oa@test.local', 'password': 'Pass12345!'}, format='json')
    assert r.status_code == 200
    assert 'access' in r.data and 'refresh' in r.data

@pytest.mark.django_db
def test_login_failure_generic(api_client, db):
    r = api_client.post('/api/v1/auth/login/', {'email': 'no@test.local', 'password': 'bad'}, format='json')
    assert r.status_code == 401
    assert r.data['detail'] == 'Invalid credentials.'

@pytest.mark.django_db
def test_wrong_role_gets_403(api_client, auditor):
    api_client.force_authenticate(auditor)
    r = api_client.post('/api/v1/admin/employees/', {'employee_code':'E1','full_name':'A','email':'a@a.com','phone':'+919999999991','team':'T','status':'INVITED'}, format='json')
    assert r.status_code == 403

@pytest.mark.django_db
def test_employee_create_writes_audit(api_client, org_admin):
    api_client.force_authenticate(org_admin)
    r = api_client.post('/api/v1/admin/employees/', {'employee_code':'EMP-9','full_name':'Audit User','email':'au@test.local','phone':'+919999999992','team':'Ops','status':'INVITED'}, format='json')
    assert r.status_code == 201
    assert AuditLog.objects.filter(action='EMPLOYEE_CREATED', object_type='Employee').exists()

@pytest.mark.django_db
def test_audit_log_append_only(db, org_admin):
    log = AuditLog.objects.create(actor=org_admin, action='X', object_type='T', object_id='1')
    log.action = 'Y'
    with pytest.raises(RuntimeError):
        log.save()
    with pytest.raises(RuntimeError):
        log.delete()

@pytest.mark.django_db
def test_suspend_employee(api_client, org_admin, employee):
    api_client.force_authenticate(org_admin)
    r = api_client.post(f'/api/v1/admin/employees/{employee.id}/suspend/')
    assert r.status_code == 200
    employee.refresh_from_db()
    assert employee.status == Employee.Status.SUSPENDED
    assert AuditLog.objects.filter(action='EMPLOYEE_SUSPENDED', object_id=str(employee.id)).exists()

@pytest.mark.django_db
def test_assignment_revoke(api_client, org_admin, employee):
    api_client.force_authenticate(org_admin)
    a = DeviceAssignment.objects.create(employee=employee, ownership_type='COMPANY', device_label='D1', created_by=org_admin)
    r = api_client.post(f'/api/v1/admin/device-assignments/{a.id}/revoke/')
    assert r.status_code == 200
    a.refresh_from_db()
    assert a.status == DeviceAssignment.Status.REVOKED
    assert AuditLog.objects.filter(action='DEVICE_ASSIGNMENT_REVOKED', object_id=str(a.id)).exists()

@pytest.mark.django_db
def test_pagination(api_client, org_admin, db):
    api_client.force_authenticate(org_admin)
    for i in range(15):
        Employee.objects.create(employee_code=f'EMP-P{i}', full_name=f'U{i}', email=f'u{i}@t.local', phone=f'+91999999{i:04d}', team='T', status='INVITED', created_by=org_admin)
    r = api_client.get('/api/v1/admin/employees/?page=1&page_size=10')
    assert r.status_code == 200
    assert r.data['count'] >= 15
    assert len(r.data['results']) == 10
