import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.employees.models import Employee

User = get_user_model()

@pytest.fixture
def api_client():
    return APIClient()

@pytest.fixture
def super_admin(db):
    return User.objects.create_user(username='sa', email='sa@test.local', password='Pass12345!', role='SUPER_ADMIN', is_staff=True, is_superuser=True)

@pytest.fixture
def org_admin(db):
    return User.objects.create_user(username='oa', email='oa@test.local', password='Pass12345!', role='ORG_ADMIN')

@pytest.fixture
def support_agent(db):
    return User.objects.create_user(username='sup', email='sup@test.local', password='Pass12345!', role='SUPPORT_AGENT')

@pytest.fixture
def auditor(db):
    return User.objects.create_user(username='aud', email='aud@test.local', password='Pass12345!', role='AUDITOR')

@pytest.fixture
def employee(db, org_admin):
    return Employee.objects.create(employee_code='EMP-T1', full_name='Test User', email='t@test.local', phone='+919999999999', team='Eng', status='INVITED', created_by=org_admin)
