import hashlib, hmac, os, time
from pathlib import Path
from urllib.parse import urlencode
from django.conf import settings
from django.core.files.storage import FileSystemStorage


class StorageError(Exception):
    pass


class LocalPrivateStorage:
    def __init__(self):
        self.root = Path(getattr(settings, 'PRIVATE_MEDIA_ROOT', settings.BASE_DIR / 'private_media'))
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        safe = Path(key)
        if safe.is_absolute() or '..' in safe.parts:
            raise StorageError('Invalid storage key')
        full = (self.root / safe).resolve()
        if self.root.resolve() not in full.parents and full != self.root.resolve():
            raise StorageError('Invalid storage key')
        full.parent.mkdir(parents=True, exist_ok=True)
        return full

    def save(self, key: str, file_obj) -> str:
        path = self._path(key)
        if path.exists():
            raise StorageError('Storage key already exists; releases are immutable')
        with path.open('wb') as f:
            for chunk in file_obj.chunks() if hasattr(file_obj, 'chunks') else iter(lambda: file_obj.read(8192), b''):
                f.write(chunk)
        return key

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def open(self, key: str, mode='rb'):
        return self._path(key).open(mode)

    def size(self, key: str) -> int:
        return self._path(key).stat().st_size

    def signed_download_url(self, key: str, ttl: int = 300) -> str:
        expires = int(time.time()) + int(ttl)
        sig = _sign(key, expires)
        base = getattr(settings, 'SITE_BASE_URL', 'http://127.0.0.1:8000').rstrip('/')
        return f"{base}/api/v1/releases/download/?{urlencode({'key': key, 'expires': expires, 'sig': sig})}"


class S3StorageAdapter:
    """S3/R2 adapter via django-storages+boto3 presigned URLs. Selected by STORAGE_BACKEND=s3.
    UNTESTED in this environment; requires AWS_* env vars. Marked clearly as per Phase 2 decision."""

    def __init__(self):
        from storages.backends.s3boto3 import S3Boto3Storage
        self.storage = S3Boto3Storage()

    def save(self, key, file_obj):
        if self.storage.exists(key):
            raise StorageError('Storage key already exists; releases are immutable')
        return self.storage.save(key, file_obj)

    def exists(self, key):
        return self.storage.exists(key)

    def open(self, key, mode='rb'):
        return self.storage.open(key, mode)

    def size(self, key):
        return self.storage.size(key)

    def signed_download_url(self, key, ttl=300):
        return self.storage.url(key, expire=ttl)


def _sign(key: str, expires: int) -> str:
    secret = getattr(settings, 'DOWNLOAD_SIGNING_SECRET', settings.SECRET_KEY).encode()
    msg = f"{key}:{expires}".encode()
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_signature(key: str, expires: str, sig: str) -> bool:
    try:
        exp = int(expires)
    except Exception:
        return False
    if exp < int(time.time()):
        return False
    expected = _sign(key, exp)
    return hmac.compare_digest(expected, sig or '')


def get_storage():
    backend = getattr(settings, 'STORAGE_BACKEND', 'local').lower()
    if backend == 's3':
        return S3StorageAdapter()
    return LocalPrivateStorage()
