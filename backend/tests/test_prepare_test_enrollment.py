import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.contrib.auth import get_user_model
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment
from apps.device_enrollment.models import DeviceInstallation, EnrollmentInvitation
from apps.audit_logs.models import AuditLog
from django.utils import timezone
from datetime import timedelta
from io import StringIO
from apps.device_enrollment.services import hash_token


@pytest.mark.django_db
def test_prepare_test_enrollment_refuses_when_debug_false(settings):
    settings.DEBUG = False
    with pytest.raises(ImproperlyConfigured):
        call_command('prepare_test_enrollment', employee_code='EMP-1006')


@pytest.mark.django_db
def test_prepare_test_enrollment_prepares_assignment(settings):
    settings.DEBUG = True
    User = get_user_model()
    org = User.objects.create_user(username='orgprep', password='p', role='ORG_ADMIN')
    emp = Employee.objects.create(employee_code='EMP-1006', full_name='Meera Nair', email='meera@example.com', status=Employee.Status.INVITED)
    asg = DeviceAssignment.objects.create(employee=emp, device_label='Old', ownership_type=DeviceAssignment.OwnershipType.COMPANY, status=DeviceAssignment.Status.PENDING, requires_admin_approval=False)
    EnrollmentInvitation.objects.create(assignment=asg, token_hash=hash_token('tok1'), token_tail='tok1tail', expires_at=timezone.now()+timedelta(hours=1))

    call_command('prepare_test_enrollment', employee_code='EMP-1006')

    asg.refresh_from_db()
    emp.refresh_from_db()
    assert emp.status in (Employee.Status.INVITED, Employee.Status.ACTIVE)
    assert asg.status != DeviceAssignment.Status.REVOKED
    assert asg.ownership_type == DeviceAssignment.OwnershipType.BYOD
    assert asg.requires_admin_approval is True
    assert not EnrollmentInvitation.objects.filter(assignment=asg, revoked_at__isnull=True, redeemed_at__isnull=True).exists()
    assert AuditLog.objects.filter(action__startswith='TEST_PREP_').exists()


@pytest.mark.django_db
def test_prepare_test_enrollment_reset_refuses_when_debug_false(settings):
    settings.DEBUG = False
    with pytest.raises(ImproperlyConfigured):
        call_command('prepare_test_enrollment', employee_code='EMP-1006', reset=True)


@pytest.mark.django_db
def test_prepare_test_enrollment_reset_revokes_enrollment(settings):
    settings.DEBUG = True
    emp = Employee.objects.create(employee_code='EMP-RST', full_name='Reset User', email='rst@example.com', status=Employee.Status.ACTIVE)
    asg = DeviceAssignment.objects.create(employee=emp, device_label='Enrolled Device', ownership_type=DeviceAssignment.OwnershipType.BYOD, status=DeviceAssignment.Status.ACTIVE, requires_admin_approval=True)
    inst = DeviceInstallation.objects.create(assignment=asg, public_key='dummy-public-key', key_fingerprint='a' * 64, app_package='com.trackingsystem.kavach', is_verified=True, is_active=True, installed_version_code=10)
    unused = EnrollmentInvitation.objects.create(assignment=asg, token_hash=hash_token('unused-token'), token_tail='unused', expires_at=timezone.now() + timedelta(hours=1))
    used = EnrollmentInvitation.objects.create(assignment=asg, token_hash=hash_token('used-token'), token_tail='used', expires_at=timezone.now() + timedelta(hours=1), redeemed_at=timezone.now())
    rows_before = (DeviceInstallation.objects.filter(assignment=asg).count(), EnrollmentInvitation.objects.filter(assignment=asg).count())

    out = StringIO()
    call_command('prepare_test_enrollment', employee_code='EMP-RST', reset=True, stdout=out)

    emp.refresh_from_db()
    asg.refresh_from_db()
    inst.refresh_from_db()
    unused.refresh_from_db()
    used.refresh_from_db()
    assert emp.status == Employee.Status.INVITED
    assert (asg.status, asg.ownership_type, asg.requires_admin_approval) == (DeviceAssignment.Status.PENDING, DeviceAssignment.OwnershipType.BYOD, True)
    assert inst.is_active is False and inst.is_verified is False
    assert unused.revoked_at is not None
    assert used.redeemed_at is not None and used.revoked_at is None
    assert rows_before == (DeviceInstallation.objects.filter(assignment=asg).count(), EnrollmentInvitation.objects.filter(assignment=asg).count())
    assert AuditLog.objects.filter(action='TEST_RESET_INSTALLATION_IS_ACTIVE_CLEARED', object_id=str(inst.id)).exists()
    assert AuditLog.objects.filter(action='TEST_RESET_INSTALLATION_IS_VERIFIED_CLEARED', object_id=str(inst.id)).exists()
    assert AuditLog.objects.filter(action='TEST_RESET_ASSIGNMENT_STATUS_RESET', object_id=str(asg.id), metadata__from='ACTIVE', metadata__to='PENDING').exists()
    assert AuditLog.objects.filter(action='TEST_RESET_EMPLOYEE_STATUS_RESET', object_id=str(emp.id), metadata__from='ACTIVE', metadata__to='INVITED').exists()
    assert AuditLog.objects.filter(action='TEST_RESET_INVITATION_REVOKED', object_id=str(unused.id)).exists()
    printed = out.getvalue()
    assert 'RESET EMP-RST' in printed and 'unused-token' not in printed and 'used-token' not in printed
