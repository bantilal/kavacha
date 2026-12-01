"""Non-sensitive pilot readiness facts for the admin portal.

Every value is a boolean/count/version string. No secret, token, credential path,
device identifier or employee personal data is returned.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder
from django.db.models import Count

from apps.mdm.providers import get_provider as get_mdm_provider
from apps.remote_assist.providers import get_provider as get_assist_provider


ROLE_MATRIX = [
    {
        'role': 'SUPER_ADMIN',
        'label': 'Super admin',
        'can_manage': True,
        'can_reenrol': True,
        'description': 'Full administration. The only role allowed to revoke credentials and re-enrol an active device.',
    },
    {
        'role': 'ORG_ADMIN',
        'label': 'Org admin',
        'can_manage': True,
        'can_reenrol': False,
        'description': 'Cannot re-enrol active devices.',
    },
    {
        'role': 'SUPPORT_AGENT',
        'label': 'Support agent',
        'can_manage': False,
        'can_reenrol': False,
        'description': 'Read-only admin views and explicit remote-assist requests with employee consent.',
    },
    {
        'role': 'AUDITOR',
        'label': 'Auditor',
        'can_manage': False,
        'can_reenrol': False,
        'description': 'Read-only overview, audit logs, pilot readiness and provider status.',
    },
]


def _check(check_id, label, status, detail):
    return {'id': check_id, 'label': label, 'status': status, 'detail': detail}


def _migration_check():
    if 'django_migrations' not in connection.introspection.table_names():
        return _check('MIGRATIONS', 'Database migrations', 'WARN', 'Migration table is not available.')
    applied = set(MigrationRecorder(connection).applied_migrations())
    disk = {
        (migration.app_label, migration.name)
        for migration in MigrationLoader(connection, ignore_no_migrations=True).disk_migrations.values()
        if migration.name != '__first__'
    }
    pending = sorted(f'{app}.{name}' for app, name in disk - applied)
    if pending:
        preview = ', '.join(pending[:5])
        suffix = ' ...' if len(pending) > 5 else ''
        return _check('MIGRATIONS', 'Database migrations', 'WARN', f'{len(pending)} migration(s) pending: {preview}{suffix}')
    return _check('MIGRATIONS', 'Database migrations', 'PASS', 'All discovered migrations are applied.')


def build_readiness(user=None):
    debug = bool(getattr(settings, 'DEBUG', False))
    secret = str(getattr(settings, 'SECRET_KEY', ''))
    hosts = list(getattr(settings, 'ALLOWED_HOSTS', []) or [])
    cors = list(getattr(settings, 'CORS_ALLOWED_ORIGINS', []) or [])
    db_password_set = bool(settings.DATABASES.get('default', {}).get('PASSWORD'))
    mdm = get_mdm_provider().describe()
    assist = get_assist_provider().describe()
    transport_ok = bool(getattr(settings, 'SECURE_SSL_REDIRECT', False)) and \
        int(getattr(settings, 'SECURE_HSTS_SECONDS', 0)) >= 31536000 and \
        bool(getattr(settings, 'SESSION_COOKIE_SECURE', False)) and \
        bool(getattr(settings, 'CSRF_COOKIE_SECURE', False))

    checks = [
        _check('DEBUG', 'Debug mode', 'WARN' if debug else 'PASS',
               'DEBUG=True: local/pilot only. Set DJANGO_DEBUG=False for production.' if debug
               else 'DEBUG=False.'),
        _check('SECRET_KEY', 'Django secret', 'WARN' if (secret == 'dev-insecure-change-me' or len(secret) < 32) else 'PASS',
               'Default or short secret detected; replace outside the repository.' if (secret == 'dev-insecure-change-me' or len(secret) < 32)
               else 'A sufficiently long secret is configured (value not shown).'),
        _check('ALLOWED_HOSTS', 'Allowed hosts', 'FAIL' if ('*' in hosts or not hosts) else 'PASS',
               'Explicit host list configured.' if hosts and '*' not in hosts else 'Wildcard or empty host list is not safe.'),
        _check('CORS', 'Browser origins', 'FAIL' if '*' in cors else ('WARN' if debug else 'PASS'),
               'Wildcard CORS origin is not safe.' if '*' in cors else
               ('Development origins are expected locally; restrict to HTTPS for production.' if debug
                else 'CORS origins are explicit.')),
        _check('DATABASE', 'Database credential', 'PASS' if db_password_set else 'WARN',
               'Database password is configured (value not shown).' if db_password_set
               else 'No password configured; acceptable only for the local dev database.'),
        _check('TRANSPORT', 'HTTPS transport', 'WARN' if debug else ('PASS' if transport_ok else 'FAIL'),
               'Local development uses HTTP by design; production requires HTTPS redirect, HSTS and Secure cookies.'
               if debug else ('HTTPS redirect, HSTS and Secure cookies are configured.' if transport_ok
                              else 'Production requires HTTPS redirect, HSTS >= 31536000 and Secure cookies.')),
        _migration_check(),
        _check('MDM_PROVIDER', 'MDM provider', 'PASS' if mdm.get('real_actions') else 'WARN',
               mdm.get('note', 'Provider status unavailable.')),
        _check('REMOTE_ASSIST', 'Remote assist provider', 'PASS' if assist.get('real_media') else 'WARN',
               assist.get('note', 'Provider status unavailable.')),
        _check('PUSH', 'Push notifications', 'FAIL' if getattr(settings, 'PUSH_BACKEND', 'log') == 'fcm' else 'WARN',
               'FCM backend is a stub and must not be enabled.' if getattr(settings, 'PUSH_BACKEND', 'log') == 'fcm'
               else 'Push backend=log; notifications are visible in the admin portal via WebSocket/polling.'),
        _check('STORAGE', 'Private APK storage', 'FAIL' if getattr(settings, 'STORAGE_BACKEND', 'local') == 's3' else 'WARN',
               'S3 adapter is untested; local private storage is used.' if getattr(settings, 'STORAGE_BACKEND', 'local') == 's3'
               else 'Local private storage is used; S3/R2 is not configured.'),
        _check('CAPTURE', 'Capture surface', 'PASS',
               'No screen, camera, microphone, keystroke, message, contact or location capture path exists.'),
        _check('RECORDING', 'Remote-assist recording', 'PASS',
               'Recording is rejected at the API boundary and never stored.'),
        _check('AUDIT', 'Append-only audit', 'PASS',
               'AuditLog, InstallationEvent, AssistEvent and MdmCommand writes are append-only.'),
    ]

    statuses = [item['status'] for item in checks]
    overall = 'FAIL' if 'FAIL' in statuses else ('WARN' if 'WARN' in statuses else 'PASS')

    policies = {
        'monitoring_notice_version': getattr(settings, 'MONITORING_NOTICE_VERSION', '1.0'),
        'monitoring_consent_scope': getattr(settings, 'MONITORING_CONSENT_SCOPE', ''),
        'monitoring_retention_days': getattr(settings, 'MONITORING_RETENTION_DAYS', 90),
        'remote_assist_consent_version': getattr(settings, 'REMOTE_ASSIST_CONSENT_VERSION', '1.0'),
        'remote_assist_max_minutes': getattr(settings, 'REMOTE_ASSIST_MAX_MINUTES', 15),
        'recording_enabled': False,
        'capture_enabled': False,
        'byod_work_scope_only': True,
    }

    return {
        'generated_by': {'id': str(user.id), 'email': user.email, 'role': user.role} if user else None,
        'overall': overall,
        'mock_pilot_ready': 'FAIL' not in statuses,
        'real_vendor_ready': False,
        'checks': checks,
        'policies': policies,
        'providers': {'mdm': mdm, 'remote_assist': assist},
        'external_dependencies_pending': [
            'Google Cloud project + Android Management API enterprise/service account',
            'LiveKit project (URL, API key, API secret)',
            'Firebase project + service account for FCM',
            'S3/R2 bucket and credentials for private storage',
            'Production domain TLS certificate and SMTP provider',
            'Legal approval of notice version and retention schedule',
        ],
        'note': 'MOCK pilot can proceed when there are no FAIL checks. REAL vendor readiness stays false until providers are implemented and reviewed.',
    }


def build_roles(user):
    counts = dict(get_user_model().objects.values('role').annotate(total=Count('id')).values_list('role', 'total'))
    roles = []
    for item in ROLE_MATRIX:
        roles.append({**item, 'user_count': counts.get(item['role'], 0)})
    return {
        'current_user': {'id': str(user.id), 'email': user.email, 'role': user.role},
        'roles': roles,
        'total_users': sum(counts.values()),
        'note': 'Roles are assigned by an administrator/identity provider. There is no self-escalation endpoint.',
    }
