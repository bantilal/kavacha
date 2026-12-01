"""DEBUG-only demo data seed. Never enable on a production deployment.

All demo rows are tied to the EMP-100x codes or a `demo/` storage key, so --reset
can only remove demo data. Audit rows written by the seed carry metadata['seed']=True.
"""
import hashlib
import secrets
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.app_releases.models import AppRelease
from apps.audit_logs.models import AuditLog
from apps.audit_logs.utils import write_audit_log
from apps.device_enrollment.models import ConsentRecord, DeviceInstallation
from apps.devices.models import DeviceAssignment
from apps.employees.models import Employee
from apps.installation_events.models import Heartbeat, InstallationEvent
from apps.mdm.models import MdmCommand
from apps.monitoring.models import ApprovedWorkApp, DataRequest, ForegroundUsage, MonitoringState
from apps.remote_assist.models import AssistEvent, AssistSession
from apps.monitoring.services import get_state
from apps.security.models import SecurityAlert

User = get_user_model()

SAMPLE_EMPLOYEES = [
    ('EMP-1001', 'Aarav Sharma', 'aarav@acme.in', '+919900000001', 'Engineering', 'ACTIVE', 'COMPANY'),
    ('EMP-1002', 'Nikita Rao', 'nikita@acme.in', '+919900000002', 'Operations', 'INVITED', 'BYOD'),
    ('EMP-1003', 'Rohan Mehta', 'rohan@acme.in', '+919900000003', 'Sales', 'ACTIVE', 'COMPANY'),
    ('EMP-1004', 'Isha Verma', 'isha@acme.in', '+919900000004', 'HR', 'SUSPENDED', 'BYOD'),
    ('EMP-1005', 'Kabir Singh', 'kabir@acme.in', '+919900000005', 'Finance', 'ACTIVE', 'COMPANY'),
    ('EMP-1006', 'Meera Nair', 'meera@acme.in', '+919900000006', 'Support', 'INVITED', 'COMPANY'),
    ('EMP-1007', 'Dev Patel', 'dev@acme.in', '+919900000007', 'Engineering', 'ACTIVE', 'BYOD'),
]
ROLE_USERS = [
    ('superadmin@kavach.local', 'superadmin', 'SUPER_ADMIN'),
    ('orgadmin@kavach.local', 'orgadmin', 'ORG_ADMIN'),
    ('support@kavach.local', 'support', 'SUPPORT_AGENT'),
    ('auditor@kavach.local', 'auditor', 'AUDITOR'),
]
DEMO_PACKAGES = [
    ('com.demo.work.crm', 'Demo Work CRM'),
    ('com.demo.work.docs', 'Demo Work Docs'),
]
SCOPES = ['device_status', 'app_version', 'approved_work_apps']


class Command(BaseCommand):
    help = 'DEBUG-only: seed realistic demo users, employees, devices, releases, heartbeats, alerts and work monitoring.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Delete ONLY demo-owned rows (EMP-100x / demo/ key / seed audit marker).')

    def handle(self, *args, **options):
        if not settings.DEBUG:
            self.stderr.write('Refusing to seed or reset demo data with DEBUG=False.')
            return
        demo_employees = Employee.objects.filter(employee_code__in=[e[0] for e in SAMPLE_EMPLOYEES])
        if options['reset']:
            self._reset(demo_employees)
            return

        self.stdout.write('Seeding role users...')
        for email, username, role in ROLE_USERS:
            if User.objects.filter(email=email).exists():
                self.stdout.write(f'  exists: {email}')
                continue
            pwd = secrets.token_urlsafe(12)
            u = User.objects.create_user(username=username, email=email, password=pwd, role=role,
                                         is_staff=(role in ('SUPER_ADMIN', 'ORG_ADMIN')))
            if role == 'SUPER_ADMIN':
                u.is_superuser = True
                u.is_staff = True
                u.save(update_fields=['is_superuser', 'is_staff'])
            self.stdout.write(f'  CREATED {role}: {email}  PASSWORD: {pwd}')

        admin_user = User.objects.filter(role='SUPER_ADMIN').first()
        self.stdout.write('Seeding releases and approved work apps...')
        for channel, code in (('development', 21), ('staging', 20), ('production', 19)):
            AppRelease.objects.get_or_create(
                package_name='com.trackingsystem.kavach', platform='android', channel=channel, version_code=code,
                defaults={
                    'version_name': f'2.{code - 18}.0', 'storage_key': f'demo/{channel}/kavach-{code}.apk',
                    'sha256': hashlib.sha256(f'demo-{code}'.encode()).hexdigest(),
                    'file_size': 1_234_567 + code, 'signing_cert_sha256': '', 'release_notes': 'Demo release — not a real APK.',
                    'status': AppRelease.Status.PUBLISHED, 'published_at': timezone.now(), 'published_by': admin_user,
                    'created_by': admin_user, 'minimum_supported_version': code - 2 if channel == 'production' else None,
                },
            )
        approved = []
        for package, label in DEMO_PACKAGES:
            obj, _ = ApprovedWorkApp.objects.get_or_create(package_name=package, defaults={'label': label, 'created_by': admin_user})
            approved.append(obj)

        self.stdout.write('Seeding employees, assignments, installations and work-scope samples...')
        demo_installations = {}
        for code, name, email, phone, team, emp_status, ownership in SAMPLE_EMPLOYEES:
            emp, created = Employee.objects.get_or_create(
                employee_code=code,
                defaults={'full_name': name, 'email': email, 'phone': phone, 'team': team,
                          'status': emp_status, 'created_by': admin_user},
            )
            if created:
                write_audit_log(actor=admin_user, action='EMPLOYEE_CREATED', object_type='Employee', object_id=emp.id,
                                metadata={'seed': True, 'employee_code': code})
            assignment, _ = DeviceAssignment.objects.get_or_create(
                employee=emp, device_label=f"{name.split()[0]} Device",
                defaults={
                    'ownership_type': ownership, 'release_channel': 'production',
                    'status': DeviceAssignment.Status.ACTIVE if emp_status == 'ACTIVE' else DeviceAssignment.Status.PENDING,
                    'requires_admin_approval': ownership == 'BYOD', 'created_by': admin_user,
                },
            )
            fingerprint = hashlib.sha256(f'demo-{code}'.encode()).hexdigest()
            demo_installations[code] = None
            inst, _ = DeviceInstallation.objects.get_or_create(
                assignment=assignment, key_fingerprint=fingerprint,
                defaults={
                    'public_key': f'DEMO PUBLIC KEY {code}', 'app_package': 'com.trackingsystem.kavach',
                    'installed_version_code': 18 if emp_status == 'ACTIVE' else None,
                    'is_verified': emp_status == 'ACTIVE', 'is_active': emp_status == 'ACTIVE',
                    'first_launch_at': timezone.now() - timedelta(days=4) if emp_status == 'ACTIVE' else None,
                    'last_seen_at': timezone.now() - timedelta(minutes=12) if emp_status == 'ACTIVE' else None,
                },
            )
            demo_installations[code] = inst
            ConsentRecord.objects.get_or_create(
                employee=emp, assignment=assignment, policy_version='1.0',
                defaults={'scope': SCOPES, 'ip': '127.0.0.1'},
            )
            if emp_status != 'ACTIVE':
                continue
            state = get_state(inst)
            if not Heartbeat.objects.filter(assignment=assignment, installation=inst).exists():
                for hours, battery, network in ((26, 72, 'wifi'), (2, 48, 'cellular')):
                    Heartbeat.objects.create(
                        assignment=assignment, installation=inst, version_code=18, os_version='14',
                        device_model='Pixel 8 (demo)', battery_pct=battery, network_type=network,
                        app_state=Heartbeat.AppState.FOREGROUND,
                    )
            for app in approved:
                ForegroundUsage.objects.get_or_create(
                    installation=inst, approved_app=app, usage_date=date.today(),
                    defaults={'foreground_seconds': 1800 if 'crm' in app.package_name else 900, 'source': 'demo_seed'},
                )
            if ownership == 'BYOD':
                state.paused = True
                state.pause_reason = 'Demo: personal time'
                state.pause_until = timezone.now() + timedelta(hours=1)
                state.save(update_fields=['paused', 'pause_reason', 'pause_until', 'updated_at'])
            InstallationEvent.objects.get_or_create(
                assignment=assignment, event_type=InstallationEvent.EventType.APP_OPENED,
                metadata={'demo': True, 'installation_id': str(inst.id)},
            )
            SecurityAlert.objects.get_or_create(
                assignment=assignment, alert_type=SecurityAlert.AlertType.DEVICE_OFFLINE,
                details={'demo': True, 'note': 'Demo low-severity sample'},
                defaults={'severity': SecurityAlert.Severity.LOW},
            )
            if code == 'EMP-1001' and not DataRequest.objects.filter(installation=inst, request_type=DataRequest.RequestType.EXPORT).exists():
                DataRequest.objects.create(installation=inst, request_type=DataRequest.RequestType.EXPORT,
                                           status=DataRequest.Status.PENDING, reason='Demo export request')

        support_user = User.objects.filter(role='SUPPORT_AGENT').order_by('id').first()
        self.stdout.write('Seeding demo MDM and remote-assist history...')
        lock_inst = demo_installations.get('EMP-1003')
        if lock_inst and not MdmCommand.objects.filter(provider_command_id='mock-demo-lock').exists():
            command = MdmCommand.objects.create(
                installation=lock_inst, action=MdmCommand.Action.LOCK,
                reason='Demo: device reported lost (mock only)', status=MdmCommand.Status.ACCEPTED,
                provider='mock', provider_command_id='mock-demo-lock',
                detail='MOCK provider accepted LOCK; no real device action was performed.',
                requested_by=admin_user,
            )
            write_audit_log(actor=admin_user, action='MDM_COMMAND_ISSUED', object_type='MdmCommand', object_id=command.id,
                            metadata={'seed': True, 'action': 'LOCK', 'provider': 'mock'})
            InstallationEvent.objects.create(
                assignment=lock_inst.assignment, event_type=InstallationEvent.EventType.MDM_COMMAND_ISSUED,
                metadata={'seed': True, 'demo': True, 'command_id': str(command.id), 'provider': 'mock'},
            )

        stopped_inst = demo_installations.get('EMP-1001')
        if stopped_inst and not AssistSession.objects.filter(provider_room='mock-room-demo-stopped').exists():
            ended = timezone.now() - timedelta(hours=2)
            session = AssistSession.objects.create(
                installation=stopped_inst, requested_by=support_user, status=AssistSession.Status.STOPPED,
                requested_mode=AssistSession.Mode.VIEW_ONLY, active_mode=AssistSession.Mode.VIEW_ONLY,
                reason='Demo: stopped screen-share help session', duration_minutes=15,
                consent_at=ended - timedelta(minutes=10), consent_version='1.0',
                started_at=ended - timedelta(minutes=10), expires_at=ended + timedelta(minutes=5),
                stopped_at=ended, stop_reason='Demo session finished', stopped_by=support_user,
                provider='mock-signaling', provider_room='mock-room-demo-stopped',
                provider_detail='MOCK provider: signaling room recorded; no media connection was opened.',
            )
            for event_type, metadata in (
                (AssistEvent.EventType.REQUESTED, {'seed': True, 'mode': 'VIEW_ONLY'}),
                (AssistEvent.EventType.CONSENTED, {'seed': True, 'mode': 'VIEW_ONLY', 'version': '1.0'}),
                (AssistEvent.EventType.STARTED, {'seed': True, 'provider': 'mock-signaling', 'recording': False}),
                (AssistEvent.EventType.STOPPED, {'seed': True, 'by': 'support'}),
            ):
                AssistEvent.objects.create(session=session, event_type=event_type, actor=support_user, metadata=metadata)

        pending_inst = demo_installations.get('EMP-1003')
        if pending_inst and not AssistSession.objects.filter(provider_room='mock-room-demo-pending').exists():
            session = AssistSession.objects.create(
                installation=pending_inst, requested_by=support_user, status=AssistSession.Status.REQUESTED,
                requested_mode=AssistSession.Mode.VIEW_ONLY, reason='Demo: employee needs help with CRM setup',
                duration_minutes=15, expires_at=timezone.now() + timedelta(minutes=30),
            )
            AssistEvent.objects.create(session=session, event_type=AssistEvent.EventType.REQUESTED,
                                       actor=support_user, metadata={'seed': True, 'mode': 'VIEW_ONLY'})
            write_audit_log(actor=support_user, action='REMOTE_ASSIST_REQUESTED', object_type='AssistSession',
                            object_id=session.id, metadata={'seed': True, 'demo': True, 'mode': 'VIEW_ONLY'})
        self.stdout.write(self.style.SUCCESS('Demo seed complete (DEBUG only).'))

    def _reset(self, demo_employees):
        codes = list(demo_employees.values_list('employee_code', flat=True))
        if not codes:
            self.stdout.write('No demo employees found; nothing removed.')
            return
        assignments = DeviceAssignment.objects.filter(employee__in=demo_employees)
        installations = DeviceInstallation.objects.filter(assignment__in=assignments)
        # Append-only models are removed via querysets here. Scope is restricted to
        # demo-owned rows; production data and role accounts are never touched.
        counts = {
            'assist_events': AssistEvent.objects.filter(session__installation__in=installations).delete()[0],
            'assist_sessions': AssistSession.objects.filter(installation__in=installations).delete()[0],
            'mdm_commands': MdmCommand.objects.filter(installation__in=installations).delete()[0],
            'data_requests': DataRequest.objects.filter(installation__in=installations).delete()[0],
            'usage_rows': ForegroundUsage.objects.filter(installation__in=installations).delete()[0],
            'monitoring_states': MonitoringState.objects.filter(installation__in=installations).delete()[0],
            'heartbeats': Heartbeat.objects.filter(assignment__in=assignments).delete()[0],
            'alerts': SecurityAlert.objects.filter(assignment__in=assignments).delete()[0],
            'events': InstallationEvent.objects.filter(assignment__in=assignments).delete()[0],
            'consents': ConsentRecord.objects.filter(assignment__in=assignments).delete()[0],
            'installations': installations.delete()[0],
            'assignments': assignments.delete()[0],
            'employees': demo_employees.delete()[0],
            'releases': AppRelease.objects.filter(storage_key__startswith='demo/').delete()[0],
            'approved_apps': ApprovedWorkApp.objects.filter(package_name__startswith='com.demo.work.').delete()[0],
            'audit': AuditLog.objects.filter(metadata__seed=True).delete()[0],
        }
        self.stdout.write(self.style.SUCCESS('Demo reset only: ' + ', '.join(f'{k}={v}' for k, v in counts.items())))
