"""Push abstraction. Log backend is active now; FCM backend is a stub for the production phase."""
import logging

from django.conf import settings

logger = logging.getLogger(__name__)


class LogPushBackend:
    """Default dev backend: logs the notification text only, never tokens or secrets."""

    def send(self, *, title, body, push_token=None):
        logger.info('PUSH(log): %s - %s', title, body)
        return True


class FcmPushBackend:
    """Stub: reads a credentials *path* from env. No Firebase account is needed yet."""

    def send(self, *, title, body, push_token=None):
        path = getattr(settings, 'FCM_CREDENTIALS_PATH', '')
        if not path:
            logger.info('PUSH(fcm stub): credentials path not configured; skipped.')
            return False
        # Production/Docker phase: initialise Firebase Admin from the path and send.
        logger.info('PUSH(fcm stub): configured path present; delivery not implemented yet.')
        return False


class PushService:
    BACKENDS = {'log': LogPushBackend, 'fcm': FcmPushBackend}

    def __init__(self, backend=None):
        name = backend or getattr(settings, 'PUSH_BACKEND', 'log')
        self.backend = self.BACKENDS.get(name, LogPushBackend)()

    def send(self, *, title, body, push_token=None):
        return self.backend.send(title=title, body=body, push_token=push_token)
