"""Alert rules with 10-minute de-duplication (Phase 4)."""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import SecurityAlert
from .notifications import broadcast_alert


def create_alert(*, alert_type, severity=SecurityAlert.Severity.MEDIUM, assignment=None, details=None, dedup_minutes=None):
    """Create an alert unless a similar unresolved one exists in the dedup window.

    Returns (alert, created). Broadcast is deferred until commit so no uncommitted
    row is ever pushed to admins.
    """
    details = details or {}
    window_minutes = int(dedup_minutes if dedup_minutes is not None else getattr(settings, 'ALERT_DEDUP_MINUTES', 10))
    cutoff = timezone.now() - timedelta(minutes=window_minutes)
    qs = SecurityAlert.objects.filter(alert_type=alert_type, created_at__gte=cutoff, resolved_at__isnull=True)
    if assignment is None:
        qs = qs.filter(assignment__isnull=True)
    else:
        qs = qs.filter(assignment=assignment)
    existing = qs.order_by('-created_at').first()
    if existing:
        return existing, False
    with transaction.atomic():
        alert = SecurityAlert.objects.create(alert_type=alert_type, severity=severity, assignment=assignment, details=details)
        transaction.on_commit(lambda: broadcast_alert(alert))
    return alert, True
