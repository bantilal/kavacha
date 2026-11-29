"""Mark devices with no recent heartbeat as OFFLINE and raise a LOW alert.

Schedule with Windows Task Scheduler in local/dev; Celery + Redis is for the
production/Docker phase. No Redis/Celery is introduced on Windows.
"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.devices.models import DeviceAssignment
from apps.installation_events.models import Heartbeat
from apps.security.models import SecurityAlert
from apps.security.services import create_alert


class Command(BaseCommand):
    help = 'Mark assignments with no recent heartbeat as OFFLINE (LOW alert), without deleting data.'

    def add_arguments(self, parser):
        parser.add_argument('--hours', type=int, default=None, help='Override OFFLINE_AFTER_HOURS.')

    def handle(self, *args, **options):
        hours = int(options['hours'] if options['hours'] is not None else getattr(settings, 'OFFLINE_AFTER_HOURS', 24))
        cutoff = timezone.now() - timezone.timedelta(hours=hours)
        last_seen = {}
        for row in Heartbeat.objects.values('assignment_id').annotate(recorded_at_max=Max('recorded_at')):
            last_seen[str(row['assignment_id'])] = row['recorded_at_max']
        changed = []
        with transaction.atomic():
            qs = DeviceAssignment.objects.select_for_update().filter(is_offline=False, status__in=[
                DeviceAssignment.Status.ACTIVE,
                DeviceAssignment.Status.ADMIN_APPROVAL_PENDING,
                DeviceAssignment.Status.INSTALLED_PENDING_LAUNCH,
            ])
            for assignment in qs:
                seen = last_seen.get(str(assignment.id))
                if seen and seen >= cutoff:
                    continue
                assignment.is_offline = True
                assignment.offline_since = seen or cutoff
                assignment.save(update_fields=['is_offline', 'offline_since', 'updated_at'])
                create_alert(alert_type=SecurityAlert.AlertType.DEVICE_OFFLINE, severity=SecurityAlert.Severity.LOW,
                             assignment=assignment, details={'hours': hours, 'last_seen_at': seen.isoformat() if seen else None})
                changed.append(str(assignment.id))
        self.stdout.write(self.style.SUCCESS(f'Offline check (hours={hours}): marked {len(changed)} assignment(s) OFFLINE.'))
        if changed:
            self.stdout.write(', '.join(changed))
