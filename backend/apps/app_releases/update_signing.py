"""Optional Ed25519 signing of update metadata (Phase 6).

The private key is never stored in the repo or read from a secret value in code:
UPDATE_SIGNING_PRIVATE_KEY is a *path* to a PEM file chosen by the operator.
If it is unset, update responses simply say signing was skipped.
"""
import base64
import json
from pathlib import Path

from django.conf import settings


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')


def sign_metadata(payload: dict) -> tuple[str | None, str]:
    """Return (base64 signature, status). Never logs or returns the private key."""
    path = str(getattr(settings, 'UPDATE_SIGNING_PRIVATE_KEY', '') or '').strip()
    if not path:
        return None, 'skipped-no-key'
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        key = serialization.load_pem_private_key(Path(path).read_bytes(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            return None, 'invalid-key-type'
        return base64.b64encode(key.sign(_canonical(payload))).decode('ascii'), 'signed'
    except Exception:
        # Deliberately generic: key paths/contents must never leak into logs or responses.
        return None, 'signing-unavailable'


def verify_metadata(payload: dict, signature: str, public_key_pem: bytes) -> bool:
    """Used by tests and by tooling that embeds the public key in the app."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        key = serialization.load_pem_public_key(public_key_pem)
        if not isinstance(key, Ed25519PublicKey):
            return False
        key.verify(base64.b64decode(signature), _canonical(payload))
        return True
    except Exception:
        return False
