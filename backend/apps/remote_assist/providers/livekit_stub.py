"""LiveKit signaling stub.

Configuration names are documented here and in .env.example, but this class never
calls LiveKit. Implement it only after a real LiveKit project/account is supplied;
never write the secret values into the repository or logs.
"""
import os

from .base import ProviderUnavailable, RemoteAssistProvider

REQUIRED_ENV = ('LIVEKIT_URL', 'LIVEKIT_API_KEY', 'LIVEKIT_API_SECRET')


class LiveKitStubProvider(RemoteAssistProvider):
    name = 'livekit-stub'

    def describe(self):
        configured = all(bool(os.getenv(name, '').strip()) for name in REQUIRED_ENV)
        return {
            'name': self.name,
            'label': 'MOCK provider (LiveKit stub)',
            'real_media': False,
            'recording': False,
            'credentials_configured': configured,
            'note': ('LiveKit credentials are present but real signaling is still disabled; '
                     if configured else 'LiveKit is not configured (LIVEKIT_URL, LIVEKIT_API_KEY, '
                                        'LIVEKIT_API_SECRET are required); ')
                    + 'the stub opens no media connection.',
        }

    def create_room(self, *, session, mode):
        raise ProviderUnavailable(
            'LiveKit provider is not implemented. Supply a real LiveKit project and '
            'LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET outside the repository first.'
        )
