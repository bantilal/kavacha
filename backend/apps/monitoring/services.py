"""Work-scope monitoring helpers (Phase 5).

The only collected categories are device status, app version, battery, network type and
daily foreground time for server-approved work apps. Never add message content, personal
app usage, photos, contacts, keystrokes, location history or passwords here.
"""
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.device_enrollment.models import ConsentRecord
from apps.devices.models import DeviceAssignment
from apps.installation_events.models import Heartbeat, InstallationEvent

from .models import ApprovedWorkApp, DataRequest, ForegroundUsage, MonitoringState

ET = InstallationEvent.EventType


def required_consent_scopes():
    configured = getattr(settings, 'MONITORING_CONSENT_SCOPE', '')
    if configured:
        return {s.strip() for s in str(configured).split(',') if s.strip()}
    return {'device_status', 'app_version', 'approved_work_apps'}


def get_state(installation):
    """Get or create state and refresh consent from the latest non-revoked ConsentRecord."""
    state, _ = MonitoringState.objects.get_or_create(installation=installation)
    latest = ConsentRecord.objects.filter(assignment=installation.assignment).order_by('-accepted_at').first()
    active = bool(latest and not latest.revoked_at and required_consent_scopes().issubset(set(latest.scope or [])))
    version = latest.policy_version if latest else ''
    if state.consent_active != active or state.consent_version != version:
        state.consent_active = active
        state.consent_version = version
        state.save(update_fields=['consent_active', 'consent_version', 'updated_at'])
    return state


def monitoring_allowed(installation):
    assignment = installation.assignment
    state = get_state(installation)
    if assignment.status != DeviceAssignment.Status.ACTIVE or not installation.is_active or not installation.is_verified:
        return False, 'Device is not active.', state
    if not state.consent_active:
        return False, 'Work monitoring consent is not active.', state
    if state.paused:
        return False, 'Monitoring is paused on this device.', state
    return True, '', state


def approved_apps_payload():
    return [{'package_name': a.package_name, 'label': a.label}
            for a in ApprovedWorkApp.objects.filter(is_active=True).order_by('label')]


def pause_monitoring(installation, reason='', duration_minutes=60):
    state = get_state(installation)
    now = timezone.now()
    state.paused = True
    state.paused_at = now
    state.pause_until = now + timedelta(minutes=max(1, min(int(duration_minutes), 1440)))
    state.pause_reason = str(reason or '')[:200]
    state.save(update_fields=['paused', 'paused_at', 'pause_until', 'pause_reason', 'updated_at'])
    InstallationEvent.objects.create(assignment=installation.assignment, event_type=ET.MONITORING_PAUSED, metadata={
        'installation_id': str(installation.id), 'pause_until': state.pause_until.isoformat(),
    })
    return state


def resume_monitoring(installation):
    state = get_state(installation)
    state.paused = False
    state.paused_at = None
    state.pause_until = None
    state.pause_reason = ''
    state.save(update_fields=['paused', 'paused_at', 'pause_until', 'pause_reason', 'updated_at'])
    InstallationEvent.objects.create(assignment=installation.assignment, event_type=ET.MONITORING_RESUMED, metadata={
        'installation_id': str(installation.id),
    })
    return state


def sync_usage(installation, usage_date, apps):
    """Idempotently store daily foreground seconds; returns (stored_count, skipped_count)."""
    approved = {a.package_name: a for a in ApprovedWorkApp.objects.filter(is_active=True)}
    stored = 0
    skipped = 0
    with transaction.atomic():
        for item in apps:
            package = str(item.get('package_name', '')).strip()
            seconds = item.get('foreground_seconds', 0)
            app = approved.get(package)
            if not app or not isinstance(seconds, int) or isinstance(seconds, bool) or seconds < 0 or seconds > 86400:
                skipped += 1
                continue
            ForegroundUsage.objects.update_or_create(
                installation=installation, approved_app=app, usage_date=usage_date,
                defaults={'foreground_seconds': seconds, 'source': 'usage_stats'},
            )
            stored += 1
        state = get_state(installation)
        state.last_usage_sync_at = timezone.now()
        state.save(update_fields=['last_usage_sync_at', 'updated_at'])
        InstallationEvent.objects.create(assignment=installation.assignment, event_type=ET.WORK_USAGE_SYNCED, metadata={
            'installation_id': str(installation.id), 'usage_date': usage_date.isoformat(),
            'stored': stored, 'skipped': skipped,
        })
    return stored, skipped


def export_payload(installation):
    state = get_state(installation)
    heartbeats = Heartbeat.objects.filter(installation=installation).order_by('recorded_at')
    usage = ForegroundUsage.objects.filter(installation=installation).select_related('approved_app').order_by('usage_date', 'approved_app__label')
    return {
        'export_type': 'WORK_MONITORING_DATA',
        'generated_at': timezone.now().isoformat(),
        'installation_id': str(installation.id),
        'employee_code': installation.assignment.employee.employee_code,
        'ownership_type': installation.assignment.ownership_type,
        'consent': {'active': state.consent_active, 'policy_version': state.consent_version},
        'pause': {'paused': state.paused, 'paused_at': state.paused_at, 'pause_until': state.pause_until, 'reason': state.pause_reason},
        'categories': {
            'device_status': [{'recorded_at': h.recorded_at.isoformat(), 'device_model': h.device_model,
                               'os_version': h.os_version, 'app_state': h.app_state} for h in heartbeats],
            'app_version': sorted({h.version_code for h in heartbeats if h.version_code is not None}),
            'battery_pct': [{'recorded_at': h.recorded_at.isoformat(), 'battery_pct': h.battery_pct} for h in heartbeats],
            'network_type': [{'recorded_at': h.recorded_at.isoformat(), 'network_type': h.network_type} for h in heartbeats],
            'approved_work_app_foreground_seconds': [
                {'date': u.usage_date.isoformat(), 'package_name': u.approved_app.package_name,
                 'label': u.approved_app.label, 'foreground_seconds': u.foreground_seconds}
                for u in usage
            ],
        },
        'requests': [{'request_type': r.request_type, 'status': r.status, 'created_at': r.created_at.isoformat()}
                     for r in DataRequest.objects.filter(installation=installation)],
    }


def delete_monitoring_data(installation):
    """Delete only monitoring samples. AuditLog/InstallationEvent/DataRequest stay append-only."""
    with transaction.atomic():
        hb, _ = Heartbeat.objects.filter(installation=installation).delete()
        usage, _ = ForegroundUsage.objects.filter(installation=installation).delete()
        state = get_state(installation)
        state.last_usage_sync_at = None
        state.save(update_fields=['last_usage_sync_at', 'updated_at'])
    return {'heartbeats_deleted': hb, 'usage_rows_deleted': usage}


def purge_old_usage(days=None):
    days = int(days if days is not None else getattr(settings, 'MONITORING_RETENTION_DAYS', 90))
    cutoff = date.today() - timedelta(days=days)
    count, _ = ForegroundUsage.objects.filter(usage_date__lt=cutoff).delete()
    return count
