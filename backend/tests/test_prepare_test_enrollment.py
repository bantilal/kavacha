import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.contrib.auth import get_user_model
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment
from apps.device_enrollment.models import EnrollmentInvitation
from apps.audit_logs.models import AuditLog
from django.utils import timezone
from datetime import timedelta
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
