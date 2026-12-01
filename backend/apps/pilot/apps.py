from django.apps import AppConfig


class PilotConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.pilot'
    verbose_name = 'Phase 9 pilot readiness'

    def ready(self):
        # Register deploy-time security checks without side effects in normal check runs.
        from . import checks  # noqa: F401
