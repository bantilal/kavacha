"""Live admin notifications. Dev uses an in-memory Channels layer (no Redis)."""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)
GROUP = 'admin_notifications'


def broadcast_alert(alert):
    """Best-effort broadcast; never breaks the request that created the alert."""
    try:
        layer = get_channel_layer()
        if layer is None:
            return False
        async_to_sync(layer.group_send)(GROUP, {
            'type': 'alert.created',
            'alert': {
                'id': str(alert.id),
                'alert_type': alert.alert_type,
                'severity': alert.severity,
                'details': alert.details,
                'created_at': alert.created_at.isoformat(),
            },
        })
        return True
    except Exception:  # pragma: no cover - dev layer may be unavailable under WSGI/tests
        logger.warning('Live alert broadcast unavailable; admin can poll /admin/security/recent-alerts/.')
        return False
