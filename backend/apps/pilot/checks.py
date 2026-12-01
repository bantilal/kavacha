"""Fail-closed deploy checks. These only run with ``manage.py check --deploy``.

They never print secret values; every message says only whether a value is safe.
"""
from django.conf import settings
from django.core.checks import Error, Warning, Tags, register


SECURITY_TAG = Tags.security


@register(SECURITY_TAG, deploy=True)
def check_production_configuration(app_configs, **kwargs):
    issues = []
    if not getattr(settings, 'DEBUG', False):
        if getattr(settings, 'SECRET_KEY', '') == 'dev-insecure-change-me' or len(getattr(settings, 'SECRET_KEY', '')) < 32:
            issues.append(Error(
                'DJANGO_SECRET_KEY must be a unique random value of at least 32 characters when DEBUG=False.',
                hint='Set DJANGO_SECRET_KEY outside the repository. Never reuse the development default.',
                id='pilot.E001',
            ))
        hosts = getattr(settings, 'ALLOWED_HOSTS', []) or []
        if '*' in hosts or not hosts:
            issues.append(Error('DJANGO_ALLOWED_HOSTS must be an explicit host list when DEBUG=False.', id='pilot.E002'))
        cors = getattr(settings, 'CORS_ALLOWED_ORIGINS', []) or []
        if '*' in cors:
            issues.append(Error('CORS_ALLOWED_ORIGINS must not contain "*" when DEBUG=False.', id='pilot.E003'))
        if not settings.DATABASES.get('default', {}).get('PASSWORD'):
            issues.append(Error('DATABASE_PASSWORD must be configured when DEBUG=False.', id='pilot.E004'))
        if not getattr(settings, 'SECURE_SSL_REDIRECT', False):
            issues.append(Error('DJANGO_SECURE_SSL_REDIRECT must be enabled when DEBUG=False.', id='pilot.E005'))
        if int(getattr(settings, 'SECURE_HSTS_SECONDS', 0)) < 31536000:
            issues.append(Error('DJANGO_SECURE_HSTS_SECONDS must be at least 31536000 when DEBUG=False.', id='pilot.E006'))
        if not getattr(settings, 'SESSION_COOKIE_SECURE', False) or not getattr(settings, 'CSRF_COOKIE_SECURE', False):
            issues.append(Error('Session and CSRF cookies must be Secure when DEBUG=False.', id='pilot.E007'))
        for name in ('SITE_BASE_URL', 'FRONTEND_BASE_URL'):
            value = getattr(settings, name, '')
            if not str(value).startswith('https://'):
                issues.append(Error(f'{name} must use https:// when DEBUG=False.', id='pilot.E008'))
        if getattr(settings, 'MDM_PROVIDER', 'mock') != 'mock':
            issues.append(Error(
                'MDM_PROVIDER is set to a non-mock provider, but only the AMAPI stub exists. Keep "mock" until a real provider is implemented and reviewed.',
                id='pilot.E009',
            ))
        if getattr(settings, 'REMOTE_ASSIST_PROVIDER', 'mock') != 'mock':
            issues.append(Error(
                'REMOTE_ASSIST_PROVIDER is set to a non-mock provider, but only the LiveKit stub exists. Keep "mock" until real signaling is implemented and reviewed.',
                id='pilot.E010',
            ))
        if getattr(settings, 'PUSH_BACKEND', 'log') == 'fcm':
            issues.append(Error('PUSH_BACKEND=fcm is a stub and is not permitted in production.', id='pilot.E011'))
        if getattr(settings, 'STORAGE_BACKEND', 'local') == 's3':
            issues.append(Warning(
                'STORAGE_BACKEND=s3 is untested. Keep "local" until the S3/R2 adapter is exercised and reviewed.',
                id='pilot.W012',
            ))
        if getattr(settings, 'CHANNEL_LAYERS', {}).get('default', {}).get('BACKEND') == 'channels.layers.InMemoryChannelLayer':
            issues.append(Warning(
                'In-memory Channels layer is single-process only. Use Redis before running multiple ASGI workers.',
                id='pilot.W013',
            ))
    return issues
