"""Generate an Ed25519 key for optional update-metadata signing.

Writes only the private key to a user-chosen path OUTSIDE the repo and prints
only the public key. Never reads or prints backend/.env or any existing secret.
"""
import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Generate an Ed25519 update-signing key; prints the public key only.'

    def add_arguments(self, parser):
        parser.add_argument('--output', required=True, help='Absolute path for the private PEM key (outside the repo).')

    def handle(self, *args, **options):
        path = Path(options['output']).expanduser().resolve()
        repo_root = settings.BASE_DIR.resolve().parent
        if path == repo_root or repo_root in path.parents:
            raise CommandError('Refusing to write a private key inside the repository. Choose a path outside it.')
        if path.exists():
            raise CommandError('Refusing to overwrite an existing key file.')

        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        key = Ed25519PrivateKey.generate()
        private_pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        public_pem = key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(private_pem)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass  # Windows ignores POSIX mode; user must secure the folder via ACLs.
        self.stdout.write(f'Private key written to: {path}')
        self.stdout.write('Set UPDATE_SIGNING_PRIVATE_KEY in backend/.env to this PATH (never paste the key).')
        self.stdout.write('Public key (embed in app tooling to verify metadata):')
        self.stdout.write(public_pem.decode('ascii'))
