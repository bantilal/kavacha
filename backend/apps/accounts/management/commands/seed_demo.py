import secrets
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment
from apps.audit_logs.utils import write_audit_log

User = get_user_model()

SAMPLE_EMPLOYEES = [
    ('EMP-1001','Aarav Sharma','aarav@acme.in','+919900000001','Engineering','ACTIVE','COMPANY'),
    ('EMP-1002','Nikita Rao','nikita@acme.in','+919900000002','Operations','INVITED','BYOD'),
    ('EMP-1003','Rohan Mehta','rohan@acme.in','+919900000003','Sales','ACTIVE','COMPANY'),
    ('EMP-1004','Isha Verma','isha@acme.in','+919900000004','HR','SUSPENDED','BYOD'),
    ('EMP-1005','Kabir Singh','kabir@acme.in','+919900000005','Finance','ACTIVE','COMPANY'),
    ('EMP-1006','Meera Nair','meera@acme.in','+919900000006','Support','INVITED','COMPANY'),
    ('EMP-1007','Dev Patel','dev@acme.in','+919900000007','Engineering','ACTIVE','BYOD'),
]

ROLE_USERS = [
    ('superadmin@kavach.local','superadmin','SUPER_ADMIN'),
    ('orgadmin@kavach.local','orgadmin','ORG_ADMIN'),
    ('support@kavach.local','support','SUPPORT_AGENT'),
    ('auditor@kavach.local','auditor','AUDITOR'),
]


class Command(BaseCommand):
    help = 'Seed demo users, employees and assignments. Prints generated passwords once.'

    def handle(self, *args, **options):
        self.stdout.write('Seeding role users...')
        for email, username, role in ROLE_USERS:
            if User.objects.filter(email=email).exists():
                self.stdout.write(f'  exists: {email}')
                continue
            pwd = secrets.token_urlsafe(12)
            u = User.objects.create_user(username=username, email=email, password=pwd, role=role, is_staff=(role in ('SUPER_ADMIN','ORG_ADMIN')))
            if role == 'SUPER_ADMIN':
                u.is_superuser = True
                u.is_staff = True
                u.save(update_fields=['is_superuser','is_staff'])
            # Print once to console only
            self.stdout.write(f'  CREATED {role}: {email}  PASSWORD: {pwd}')

        admin_user = User.objects.filter(role='SUPER_ADMIN').first()
        self.stdout.write('Seeding employees...')
        for code, name, email, phone, team, estatus, ownership in SAMPLE_EMPLOYEES:
            emp, created = Employee.objects.get_or_create(
                employee_code=code,
                defaults={'full_name': name, 'email': email, 'phone': phone, 'team': team, 'status': estatus, 'created_by': admin_user}
            )
            if created:
                write_audit_log(actor=admin_user, action='EMPLOYEE_CREATED', object_type='Employee', object_id=emp.id, metadata={'seed': True, 'employee_code': code})
                DeviceAssignment.objects.create(
                    employee=emp,
                    ownership_type=ownership,
                    device_label=f"{name.split()[0]} Device",
                    release_channel='production',
                    status='PENDING' if estatus == 'INVITED' else 'ACTIVE',
                    requires_admin_approval=(ownership == 'BYOD'),
                    created_by=admin_user,
                )
                self.stdout.write(f'  created {code}')
            else:
                self.stdout.write(f'  exists {code}')
        self.stdout.write(self.style.SUCCESS('Seed complete.'))
