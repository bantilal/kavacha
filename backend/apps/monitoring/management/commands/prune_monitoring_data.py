"""Delete only expired work-app usage rows. Audit/event tables are never touched."""
from django.conf import settings
from django.core.management.base import BaseCommand

from apps.audit_logs.utils import write_audit_log
from apps.monitoring.services import purge_old_usage


class Command(BaseCommand):
    help = 'Prune approved work-app daily usage older than MONITORING_RETENTION_DAYS.'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=None)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        days = options['days'] if options['days'] is not None else int(getattr(settings, 'MONITORING_RETENTION_DAYS', 90))
        if days < 1:
            raise ValueError('days must be positive')
        if options['dry_run']:
            from datetime import date, timedelta
            from apps.monitoring.models import ForegroundUsage
            cutoff = date.today() - timedelta(days=days)
            count = ForegroundUsage.objects.filter(usage_date__lt=cutoff).count()
            self.stdout.write(f'DRY RUN: {count} usage row(s) older than {days} day(s) would be deleted.')
            return
        deleted = purge_old_usage(days)
        write_audit_log(actor=None, action='MONITORING_DATA_PRUNED', object_type='ForegroundUsage',
                        metadata={'days': days, 'deleted': deleted})
        self.stdout.write(f'Deleted {deleted} expired work-app usage row(s).')
