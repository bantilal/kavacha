"""Delete heartbeats older than the configurable retention window (default 90 days)."""
from django.conf import settings
from django.core.management.base import BaseCommand

from apps.installation_events.services import purge_old_heartbeats


class Command(BaseCommand):
    help = 'Retention helper: delete old Heartbeat rows only (audit/event tables are never deleted).'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=None, help='Override HEARTBEAT_RETENTION_DAYS.')

    def handle(self, *args, **options):
        days = int(options['days'] if options['days'] is not None else getattr(settings, 'HEARTBEAT_RETENTION_DAYS', 90))
        count = purge_old_heartbeats(days)
        self.stdout.write(self.style.SUCCESS(f'Deleted {count} heartbeat(s) older than {days} day(s).'))
