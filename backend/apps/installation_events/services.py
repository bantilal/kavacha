"""Status engine for installation/distribution tracking (Phase 4).

Devices report events and heartbeats only. Verified/active status is never derived
from a device-reported event; it comes from server-side enrollment approval.
"""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.app_releases.models import AppRelease
from apps.device_enrollment.models import DeviceInstallation, EnrollmentInvitation
from apps.devices.models import DeviceAssignment

from .models import Heartbeat, InstallationEvent

ET = InstallationEvent.EventType

STAGES = {
    'INVITED': 'Invited',
    'LINK_OPENED': 'Link opened',
    'DOWNLOADED': 'Downloaded',
    'INSTALLED_PENDING_LAUNCH': 'Installed - awaiting first launch',
    'ADMIN_APPROVAL_PENDING': 'Awaiting approval',
    'ACTIVE': 'Active',
    'VERIFICATION_FAILED': 'Verification failed',
    'REVOKED': 'Revoked',
    'UPDATE_AVAILABLE': 'Update available',
    'OFFLINE': 'Offline',
}


def latest_installation(assignment):
    return DeviceInstallation.objects.filter(assignment=assignment).order_by('-created_at').first()


def latest_heartbeat(assignment):
    return Heartbeat.objects.filter(assignment=assignment).order_by('-recorded_at').first()


def _has_event(assignment, *event_types):
    return InstallationEvent.objects.filter(assignment=assignment, event_type__in=event_types).exists()


def _update_available(assignment, installation):
    if not installation or not installation.installed_version_code:
        return False
    return AppRelease.objects.filter(
        status=AppRelease.Status.PUBLISHED,
        channel=assignment.release_channel,
        version_code__gt=installation.installed_version_code,
    ).exists()


def compute_status(assignment):
    """Return {'stage', 'badge', ...} for one assignment. No device-reported event can verify a device."""
    installation = latest_installation(assignment)
    heartbeat = latest_heartbeat(assignment)
    events = set(InstallationEvent.objects.filter(assignment=assignment).values_list('event_type', flat=True))
    invited = bool(events & {ET.INVITATION_CREATED, ET.LINK_OPENED, ET.DOWNLOAD_AUTHORIZED}) or EnrollmentInvitation.objects.filter(assignment=assignment).exists()
    link_opened = ET.LINK_OPENED in events
    downloaded = ET.DOWNLOAD_AUTHORIZED in events or ET.DOWNLOAD_COMPLETED in events
    first_launch = bool(ET.FIRST_LAUNCH in events or ET.APP_OPENED in events or (installation and installation.first_launch_at))
    installed = ET.DOWNLOAD_COMPLETED in events and not first_launch
    offline = bool(assignment.is_offline)

    if assignment.status == DeviceAssignment.Status.REVOKED:
        stage = 'REVOKED'
    elif assignment.status == DeviceAssignment.Status.VERIFICATION_FAILED:
        stage = 'VERIFICATION_FAILED'
    elif assignment.status == DeviceAssignment.Status.ACTIVE:
        stage = 'ACTIVE'
    elif assignment.status == DeviceAssignment.Status.ADMIN_APPROVAL_PENDING:
        stage = 'ADMIN_APPROVAL_PENDING'
    elif _update_available(assignment, installation) and installation and installation.is_verified:
        stage = 'UPDATE_AVAILABLE'
    elif installed:
        stage = 'INSTALLED_PENDING_LAUNCH'
    elif downloaded:
        stage = 'DOWNLOADED'
    elif link_opened:
        stage = 'LINK_OPENED'
    elif invited:
        stage = 'INVITED'
    else:
        stage = 'INVITED'

    if offline and stage in ('ACTIVE', 'ADMIN_APPROVAL_PENDING', 'INSTALLED_PENDING_LAUNCH'):
        badge = STAGES['OFFLINE']
    else:
        badge = STAGES[stage]
    return {
        'assignment_id': str(assignment.id),
        'employee': assignment.employee.full_name,
        'employee_code': assignment.employee.employee_code,
        'device_label': assignment.device_label,
        'assignment_status': assignment.status,
        'stage': stage,
        'badge': badge,
        'invited': invited,
        'link_opened': link_opened,
        'downloaded': downloaded,
        'installed': installed,
        'first_launch': first_launch,
        'awaiting_approval': assignment.status == DeviceAssignment.Status.ADMIN_APPROVAL_PENDING,
        'active': assignment.status == DeviceAssignment.Status.ACTIVE,
        'is_offline': offline,
        'update_available': stage == 'UPDATE_AVAILABLE',
        'verification_failed': assignment.status == DeviceAssignment.Status.VERIFICATION_FAILED,
        'revoked': assignment.status == DeviceAssignment.Status.REVOKED,
        'last_heartbeat_at': heartbeat.recorded_at if heartbeat else None,
        'installed_version_code': installation.installed_version_code if installation else None,
        'device_model': heartbeat.device_model if heartbeat else '',
    }


def distribution_rows(limit=200):
    qs = DeviceAssignment.objects.select_related('employee').all().order_by('-created_at')[:limit]
    return [compute_status(a) for a in qs]


def funnel_counts():
    rows = distribution_rows(limit=100000)
    return {key: sum(1 for r in rows if r[flag]) for key, flag in (
        ('invited', 'invited'),
        ('link_opened', 'link_opened'),
        ('downloaded', 'downloaded'),
        ('installed', 'installed'),
        ('awaiting_approval', 'awaiting_approval'),
        ('active', 'active'),
        ('offline', 'is_offline'),
    )}


def timeline(assignment):
    installation = latest_installation(assignment)
    heartbeat = latest_heartbeat(assignment)
    events = InstallationEvent.objects.filter(assignment=assignment).order_by('created_at').values('id', 'event_type', 'metadata', 'created_at')
    return {
        'assignment': str(assignment.id),
        'status': assignment.status,
        **compute_status(assignment),
        'events': list(events),
        'last_heartbeat': (
            {'recorded_at': heartbeat.recorded_at, 'version_code': heartbeat.version_code, 'os_version': heartbeat.os_version,
             'device_model': heartbeat.device_model, 'battery_pct': heartbeat.battery_pct, 'network_type': heartbeat.network_type,
             'app_state': heartbeat.app_state}
            if heartbeat else None
        ),
        'installed_version_code': installation.installed_version_code if installation else None,
        'device_model': heartbeat.device_model if heartbeat else '',
    }


def recent_activity(limit=10):
    qs = InstallationEvent.objects.select_related('assignment', 'assignment__employee').order_by('-created_at')[:limit]
    return [{
        'id': str(e.id),
        'event_type': e.event_type,
        'employee': e.assignment.employee.full_name,
        'employee_code': e.assignment.employee.employee_code,
        'created_at': e.created_at,
    } for e in qs]


def purge_old_heartbeats(days=None):
    days = int(days if days is not None else getattr(settings, 'HEARTBEAT_RETENTION_DAYS', 90))
    cutoff = timezone.now() - timedelta(days=days)
    count, _ = Heartbeat.objects.filter(recorded_at__lt=cutoff).delete()
    return count
