from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit_logs.utils import write_audit_log
from apps.device_enrollment.models import DeviceInstallation, EnrollmentInvitation
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee


class Command(BaseCommand):
    help = 'DEBUG-only: prepare a clean BYOD enrollment assignment for a test employee (--reset revokes an existing enrollment).'

    def add_arguments(self, parser):
        parser.add_argument('--employee-code', required=True)
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Test-only reset: revoke active credentials and return the assignment/employee to the pre-approval state.',
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise ImproperlyConfigured('prepare_test_enrollment is DEBUG-only and refuses to run when DEBUG=False.')
        code = options['employee_code']
        reset = bool(options.get('reset'))
        prefix = 'TEST_RESET_' if reset else 'TEST_PREP_'
        try:
            emp = Employee.objects.get(employee_code=code)
        except Employee.DoesNotExist as exc:
            raise CommandError(f'Employee not found: {code}') from exc

        now = timezone.now()
        changed = {
            'mode': 'RESET' if reset else 'PREPARE',
            'employee': str(emp.id),
            'revoked_invitations': [],
            'revoked_installations': [],
            'assignment': None,
        }

        with transaction.atomic():
            asg_qs = DeviceAssignment.objects.select_for_update().filter(employee=emp)
            assignments = list(asg_qs)

            # Unused invitations are revoked, never deleted (append-only data stays).
            for inv in EnrollmentInvitation.objects.select_for_update().filter(assignment__employee=emp, revoked_at__isnull=True, redeemed_at__isnull=True):
                inv.revoked_at = now
                inv.save(update_fields=['revoked_at', 'updated_at'])
                write_audit_log(actor=None, action=f'{prefix}INVITATION_REVOKED', object_type='EnrollmentInvitation', object_id=inv.id, metadata={'employee_code': code, 'reason': 'prepare_test_enrollment'})
                changed['revoked_invitations'].append(str(inv.id))

            # --reset also revokes verified/active installations (i.e. issued device credentials).
            inst_qs = DeviceInstallation.objects.select_for_update().filter(assignment__employee=emp)
            if reset:
                inst_qs = inst_qs.filter(Q(is_active=True) | Q(is_verified=True))
            else:
                inst_qs = inst_qs.filter(is_active=True, is_verified=False)
            for inst in inst_qs:
                fields = []
                if inst.is_active:
                    inst.is_active = False
                    fields.append('is_active')
                if reset and inst.is_verified:
                    inst.is_verified = False
                    fields.append('is_verified')
                if not fields:
                    continue
                inst.save(update_fields=fields + ['updated_at'])
                for field in fields:
                    write_audit_log(actor=None, action=f'{prefix}INSTALLATION_{field.upper()}_CLEARED', object_type='DeviceInstallation', object_id=inst.id, metadata={'employee_code': code, 'assignment': str(inst.assignment_id), 'reason': 'prepare_test_enrollment'})
                changed['revoked_installations'].append({'id': str(inst.id), 'fields': fields})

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
                write_audit_log(actor=None, action=f'{prefix}ASSIGNMENT_CREATED', object_type='DeviceAssignment', object_id=target.id, metadata={'employee_code': code})
            else:
                updates = []
                if reset and target.status != DeviceAssignment.Status.REVOKED and target.status != DeviceAssignment.Status.PENDING:
                    old_status = target.status
                    target.status = DeviceAssignment.Status.PENDING
                    updates.append('status')
                    write_audit_log(actor=None, action=f'{prefix}ASSIGNMENT_STATUS_RESET', object_type='DeviceAssignment', object_id=target.id, metadata={'employee_code': code, 'from': old_status, 'to': target.status})
                if target.ownership_type != DeviceAssignment.OwnershipType.BYOD:
                    target.ownership_type = DeviceAssignment.OwnershipType.BYOD
                    updates.append('ownership_type')
                    write_audit_log(actor=None, action=f'{prefix}ASSIGNMENT_OWNERSHIP_UPDATED', object_type='DeviceAssignment', object_id=target.id, metadata={'employee_code': code, 'to': target.ownership_type})
                if not target.requires_admin_approval:
                    target.requires_admin_approval = True
                    updates.append('requires_admin_approval')
                    write_audit_log(actor=None, action=f'{prefix}ASSIGNMENT_APPROVAL_UPDATED', object_type='DeviceAssignment', object_id=target.id, metadata={'employee_code': code, 'to': True})
                if target.status == DeviceAssignment.Status.REVOKED:
                    raise CommandError('Target assignment unexpectedly revoked')
                if updates:
                    target.save(update_fields=updates + ['updated_at'])

            if reset:
                if emp.status != Employee.Status.INVITED:
                    old_status = emp.status
                    emp.status = Employee.Status.INVITED
                    emp.save(update_fields=['status', 'updated_at'])
                    write_audit_log(actor=None, action=f'{prefix}EMPLOYEE_STATUS_RESET', object_type='Employee', object_id=emp.id, metadata={'employee_code': code, 'from': old_status, 'to': emp.status})
            elif emp.status not in (Employee.Status.INVITED, Employee.Status.ACTIVE):
                emp.status = Employee.Status.INVITED
                emp.save(update_fields=['status', 'updated_at'])
                write_audit_log(actor=None, action=f'{prefix}EMPLOYEE_STATUS_UPDATED', object_type='Employee', object_id=emp.id, metadata={'employee_code': code, 'status': emp.status})

            changed['assignment'] = {
                'id': str(target.id),
                'status': target.status,
                'ownership_type': target.ownership_type,
                'requires_admin_approval': target.requires_admin_approval,
                'device_label': target.device_label,
            }

        self.stdout.write(self.style.SUCCESS(f"{changed['mode']} {code}"))
        self.stdout.write(str(changed))
