import hashlib, os, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path
from django.conf import settings


class ApkValidationError(Exception):
    pass


MAX_APK_SIZE = 200 * 1024 * 1024  # 200MB


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def validate_apk(file_obj, expected_package=None):
    """Validate uploaded APK. Returns dict with package_name, version_code, version_name, signing_cert_sha256, sha256, file_size."""
    if hasattr(file_obj, 'size') and file_obj.size > MAX_APK_SIZE:
        raise ApkValidationError('APK exceeds max size (200MB).')
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / 'upload.apk'
        size = 0
        hasher = hashlib.sha256()
        with tmp.open('wb') as f:
            for chunk in file_obj.chunks() if hasattr(file_obj, 'chunks') else iter(lambda: file_obj.read(8192), b''):
                f.write(chunk)
                hasher.update(chunk)
                size += len(chunk)
                if size > MAX_APK_SIZE:
                    raise ApkValidationError('APK exceeds max size (200MB).')
        if size == 0:
            raise ApkValidationError('Empty file.')
        if not zipfile.is_zipfile(tmp):
            raise ApkValidationError('File is not a valid APK/zip.')
        with zipfile.ZipFile(tmp) as z:
            names = z.namelist()
            if 'AndroidManifest.xml' not in names:
                raise ApkValidationError('APK missing AndroidManifest.xml.')

        meta = _extract_metadata(tmp)
        if expected_package and meta.get('package_name') and meta['package_name'] != expected_package:
            raise ApkValidationError(f"Package mismatch: {meta.get('package_name')} != {expected_package}")
        meta['sha256'] = hasher.hexdigest()
        meta['file_size'] = size
        return meta


def _extract_metadata(apk_path: Path) -> dict:
    # Prefer aapt2/apksigner from Android SDK build-tools
    build_tools = Path(getattr(settings, 'ANDROID_BUILD_TOOLS_DIR', r'D:\TrackingSystem\Android\SDK\build-tools'))
    aapt2 = _find_tool(build_tools, 'aapt2.exe')
    apksigner = _find_tool(build_tools, 'apksigner.bat')
    meta = {'package_name': None, 'version_code': None, 'version_name': None, 'signing_cert_sha256': ''}
    if aapt2:
        try:
            out = subprocess.check_output([str(aapt2), 'dump', 'badging', str(apk_path)], text=True, stderr=subprocess.STDOUT, timeout=60)
            m = re.search(r"package: name='([^']+)' versionCode='(\d+)'(?: versionName='([^']*)')?", out)
            if m:
                meta['package_name'] = m.group(1)
                meta['version_code'] = int(m.group(2))
                meta['version_name'] = m.group(3) or ''
        except Exception:
            pass
    if apksigner:
        try:
            out = subprocess.check_output([str(apksigner), 'verify', '--print-certs', str(apk_path)], text=True, stderr=subprocess.STDOUT, timeout=60)
            m = re.search(r'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F:]+)', out)
            if m:
                meta['signing_cert_sha256'] = m.group(1).replace(':', '').lower()
        except Exception:
            pass
    if not meta.get('package_name') or meta.get('version_code') is None:
        meta = _androguard_fallback(apk_path, meta)
    return meta


def _find_tool(build_tools: Path, name: str):
    if not build_tools.exists():
        return None
    candidates = sorted(build_tools.glob(f'*/{name}'), reverse=True)
    return candidates[0] if candidates else None


def _androguard_fallback(apk_path: Path, meta: dict) -> dict:
    try:
        from androguard.core.apk import APK
        a = APK(str(apk_path))
        meta['package_name'] = meta.get('package_name') or a.get_package()
        vc = a.get_androidversion_code()
        meta['version_code'] = meta.get('version_code') if meta.get('version_code') is not None else (int(vc) if vc else None)
        meta['version_name'] = meta.get('version_name') or (a.get_androidversion_name() or '')
        if not meta.get('signing_cert_sha256'):
            certs = a.get_certificates_der_v2() or a.get_certificates_der_v3() or a.get_certificates_der_v1()
            if certs:
                meta['signing_cert_sha256'] = hashlib.sha256(certs[0]).hexdigest()
    except Exception:
        pass
    return meta
