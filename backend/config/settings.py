"""
Django settings for config project.
"""
from pathlib import Path
import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'dev-insecure-change-me')
DEBUG = os.getenv('DJANGO_DEBUG', 'True').lower() in ('1', 'true', 'yes')
ALLOWED_HOSTS = [h.strip() for h in os.getenv('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost,10.0.2.2').split(',') if h.strip()]


def _env_bool(name, default=False):
    return os.getenv(name, str(default)).lower() in ('1', 'true', 'yes')


# Phase 9 - transport security. Development stays unchanged; DEBUG=False uses
# secure defaults unless an operator explicitly overrides them.
SECURE_SSL_REDIRECT = _env_bool('DJANGO_SECURE_SSL_REDIRECT', not DEBUG)
SECURE_HSTS_SECONDS = int(os.getenv('DJANGO_SECURE_HSTS_SECONDS', '31536000' if not DEBUG else '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool('DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS', not DEBUG)
SECURE_HSTS_PRELOAD = _env_bool('DJANGO_SECURE_HSTS_PRELOAD', not DEBUG)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = os.getenv('DJANGO_SECURE_REFERRER_POLICY', 'same-origin')
SESSION_COOKIE_SECURE = _env_bool('DJANGO_SESSION_COOKIE_SECURE', not DEBUG)
CSRF_COOKIE_SECURE = _env_bool('DJANGO_CSRF_COOKIE_SECURE', not DEBUG)
X_FRAME_OPTIONS = 'DENY'
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]


INSTALLED_APPS = [
    # Must be first: Channels/Daphne replaces the dev WSGI runserver with an ASGI server.
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party
    'rest_framework',
    'corsheaders',
    'channels',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    # Local apps
    'apps.accounts',
    'apps.employees',
    'apps.devices',
    'apps.app_releases',
    'apps.app_distribution',
    'apps.device_enrollment',
    'apps.installation_events',
    'apps.monitoring',
    'apps.mdm',
    'apps.remote_assist',
    'apps.pilot',
    'apps.security',
    'apps.audit_logs',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'
# Dev only: in-memory channel layer (single process, no Redis). Production/Docker phase uses Redis.
CHANNEL_LAYERS = {'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}}

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DATABASE_NAME', 'employee_monitoring_db'),
        'USER': os.getenv('DATABASE_USER', 'postgres'),
        'PASSWORD': os.getenv('DATABASE_PASSWORD', ''),
        'HOST': os.getenv('DATABASE_HOST', '127.0.0.1'),
        'PORT': os.getenv('DATABASE_PORT', '5432'),
    }
}

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'config.pagination.DefaultPagination',
    'PAGE_SIZE': 10,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '30/minute',
        'user': '120/minute',
        'login': '5/minute',
        'enrollment': '20/minute',
        'device_event': '60/minute',
        'heartbeat': '30/minute',
        'pilot': '10/minute',
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

CORS_ALLOWED_ORIGINS = [o.strip() for o in os.getenv('CORS_ALLOWED_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173,http://localhost,https://localhost,capacitor://localhost').split(',') if o.strip()]
CORS_ALLOW_CREDENTIALS = True

# Phase 2
STORAGE_BACKEND = os.getenv('STORAGE_BACKEND', 'local')  # local | s3 (S3 adapter untested)
PRIVATE_MEDIA_ROOT = BASE_DIR / 'private_media'
DOWNLOAD_SIGNING_SECRET = os.getenv('DOWNLOAD_SIGNING_SECRET', SECRET_KEY)
SITE_BASE_URL = os.getenv('SITE_BASE_URL', 'http://127.0.0.1:8000')
FRONTEND_BASE_URL = os.getenv('FRONTEND_BASE_URL', 'http://localhost:5173')
APP_PACKAGE_ID = os.getenv('APP_PACKAGE_ID', 'com.trackingsystem.kavach')
ANDROID_BUILD_TOOLS_DIR = os.getenv('ANDROID_BUILD_TOOLS_DIR', r'D:\TrackingSystem\Android\SDK\build-tools')

# Phase 3
EMAIL_BACKEND = os.getenv('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'noreply@kavach.local')
DEVICE_JWT_SECRET = os.getenv('DEVICE_JWT_SECRET', SECRET_KEY)
DEVICE_ACCESS_MINUTES = int(os.getenv('DEVICE_ACCESS_MINUTES', '15'))
DEVICE_REFRESH_DAYS = int(os.getenv('DEVICE_REFRESH_DAYS', '30'))
OTP_EXP_MINUTES = int(os.getenv('OTP_EXP_MINUTES', '10'))
OTP_MAX_ATTEMPTS = int(os.getenv('OTP_MAX_ATTEMPTS', '5'))
OTP_RESEND_COOLDOWN_SECONDS = int(os.getenv('OTP_RESEND_COOLDOWN_SECONDS', '60'))
ENROLLMENT_CHALLENGE_EXP_MINUTES = int(os.getenv('ENROLLMENT_CHALLENGE_EXP_MINUTES', '2'))
# Local-dev only: returns OTP in API response. NEVER enable in production.
DEV_SHOW_OTP = os.getenv('DEV_SHOW_OTP', 'False').lower() in ('1', 'true', 'yes')
if DEV_SHOW_OTP and not DEBUG:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured('DEV_SHOW_OTP=True is not allowed when DEBUG=False. Disable DEV_SHOW_OTP for non-debug environments.')

# Phase 4
OFFLINE_AFTER_HOURS = int(os.getenv('OFFLINE_AFTER_HOURS', '24'))
HEARTBEAT_RETENTION_DAYS = int(os.getenv('HEARTBEAT_RETENTION_DAYS', '90'))
DEVICE_EVENT_MAX_BYTES = int(os.getenv('DEVICE_EVENT_MAX_BYTES', '8192'))
ALERT_DEDUP_MINUTES = int(os.getenv('ALERT_DEDUP_MINUTES', '10'))
PUSH_BACKEND = os.getenv('PUSH_BACKEND', 'log')  # log | fcm (fcm is a stub until production phase)
FCM_CREDENTIALS_PATH = os.getenv('FCM_CREDENTIALS_PATH', '')  # path only; never a credential value in env

# Phase 6 - optional Ed25519 update-metadata signing (path to a PEM file OUTSIDE the repo).
UPDATE_SIGNING_PRIVATE_KEY = os.getenv('UPDATE_SIGNING_PRIVATE_KEY', '')

# Phase 5 - work-scope monitoring/privacy. Only these narrow scopes are honoured.
MONITORING_RETENTION_DAYS = int(os.getenv('MONITORING_RETENTION_DAYS', '90'))
MONITORING_NOTICE_VERSION = os.getenv('MONITORING_NOTICE_VERSION', '1.0')
MONITORING_CONSENT_SCOPE = os.getenv('MONITORING_CONSENT_SCOPE', 'device_status,app_version,approved_work_apps')
WORK_USAGE_MAX_APPS = int(os.getenv('WORK_USAGE_MAX_APPS', '50'))
WORK_USAGE_MAX_DAYS_OLD = int(os.getenv('WORK_USAGE_MAX_DAYS_OLD', '30'))

# Phase 7 - MDM provider boundary. 'mock' is safe locally; 'amapi' is a stub until
# a real Google Cloud enterprise/vendor is chosen and credentials are supplied.
MDM_PROVIDER = os.getenv('MDM_PROVIDER', 'mock')
MDM_MOCK_FAIL_COMMANDS = os.getenv('MDM_MOCK_FAIL_COMMANDS', 'False').lower() in ('1', 'true', 'yes')

# Phase 8 - remote assist. Signaling stays behind a provider; no media/recording path exists.
REMOTE_ASSIST_PROVIDER = os.getenv('REMOTE_ASSIST_PROVIDER', 'mock')
REMOTE_ASSIST_MAX_MINUTES = min(max(int(os.getenv('REMOTE_ASSIST_MAX_MINUTES', '15')), 1), 60)
REMOTE_ASSIST_CONSENT_VERSION = os.getenv('REMOTE_ASSIST_CONSENT_VERSION', '1.0')
