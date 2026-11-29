from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.audit_logs.utils import write_audit_log
from apps.device_enrollment.models import DeviceInstallation, EnrollmentInvitation
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee


class Command(BaseCommand):
    help = 'DEBUG-only: prepare a clean BYOD enrollment assignment for a test employee.'

    def add_arguments(self, parser):
        parser.add_argument('--employee-code', required=True)

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise ImproperlyConfigured('prepare_test_enrollment is DEBUG-only and refuses to run when DEBUG=False.')
        code = options['employee_code']
        try:
            emp = Employee.objects.get(employee_code=code)
        except Employee.DoesNotExist as exc:
            raise CommandError(f'Employee not found: {code}') from exc

        now = timezone.now()
        changed = {'revoked_invitations': [], 'deactivated_installations': [], 'assignment': None, 'employee': str(emp.id)}

        with transaction.atomic():
            asg_qs = DeviceAssignment.objects.select_for_update().filter(employee=emp)
            assignments = list(asg_qs)
            for inv in EnrollmentInvitation.objects.select_for_update().filter(assignment__employee=emp, revoked_at__isnull=True, redeemed_at__isnull=True):
                inv.revoked_at = now
                inv.save(update_fields=['revoked_at', 'updated_at'])
                write_audit_log(actor=None, action='TEST_PREP_INVITATION_REVOKED', object_type='EnrollmentInvitation', object_id=inv.id, metadata={'employee_code': code, 'reason': 'prepare_test_enrollment'})
                changed['revoked_invitations'].append(str(inv.id))

            for inst in DeviceInstallation.objects.select_for_update().filter(assignment__employee=emp, is_verified=False, is_active=True):
                inst.is_active = False
                inst.save(update_fields=['is_active', 'updated_at'])
                write_audit_log(actor=None, action='TEST_PREP_INSTALLATION_DEACTIVATED', object_type='DeviceInstallation', object_id=inst.id, metadata={'employee_code': code, 'reason': 'prepare_test_enrollment'})
                changed['deactivated_installations'].append(str(inst.id))

            target = None
            for a in assignments:
                if a.status != DeviceAssignment.Status.REVOKED and a.ownership_type == DeviceAssignment.OwnershipType.BYOD:
                    target = a
                    break
            if target is None:
                for a in assignments:
                    if a.status != DeviceAssignment.Status.REVOKED:
                        target = a
                        break
            if target is None:
                target = DeviceAssignment.objects.create(
                    employee=emp,
                    device_label=f'{emp.full_name} BYOD Test Device',
                    ownership_type=DeviceAssignment.OwnershipType.BYOD,
                    status=DeviceAssignment.Status.PENDING,
                    requires_admin_approval=True,
                )
                write_audit_log(actor=None, action='TEST_PREP_ASSIGNMENT_CREATED', object_type='DeviceAssignment', object_id=target.id, metadata={'employee_code': code})
            else:
                updates = []
                if target.ownership_type != DeviceAssignment.OwnershipType.BYOD:
                    target.ownership_type = DeviceAssignment.OwnershipType.BYOD
                    updates.append('ownership_type')
                if not target.requires_admin_approval:
                    target.requires_admin_approval = True
                    updates.append('requires_admin_approval')
                if target.status == DeviceAssignment.Status.REVOKED:
                    raise CommandError('Target assignment unexpectedly revoked')
                if updates:
                    target.save(update_fields=updates + ['updated_at'])
                    write_audit_log(actor=None, action='TEST_PREP_ASSIGNMENT_UPDATED', object_type='DeviceAssignment', object_id=target.id, metadata={'employee_code': code, 'fields': updates})

            if emp.status not in (Employee.Status.INVITED, Employee.Status.ACTIVE):
                emp.status = Employee.Status.INVITED
                emp.save(update_fields=['status', 'updated_at'])
                write_audit_log(actor=None, action='TEST_PREP_EMPLOYEE_STATUS_UPDATED', object_type='Employee', object_id=emp.id, metadata={'employee_code': code, 'status': emp.status})

            changed['assignment'] = {
                'id': str(target.id),
                'status': target.status,
                'ownership_type': target.ownership_type,
                'requires_admin_approval': target.requires_admin_approval,
                'device_label': target.device_label,
            }

        self.stdout.write(self.style.SUCCESS(f"Prepared {code}"))
        self.stdout.write(str(changed))
