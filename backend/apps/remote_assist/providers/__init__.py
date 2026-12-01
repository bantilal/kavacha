from django.conf import settings

from .base import ProviderUnavailable, RemoteAssistProvider
from .livekit_stub import LiveKitStubProvider
from .mock_signaling import MockSignaling

_MOCK = MockSignaling()


def get_provider() -> RemoteAssistProvider:
    name = str(getattr(settings, 'REMOTE_ASSIST_PROVIDER', 'mock') or 'mock').lower()
    if name in {'mock', 'mock-signaling'}:
        return _MOCK
    if name in {'livekit', 'livekit-stub', 'stub'}:
        return LiveKitStubProvider()
    raise ProviderUnavailable(f'Unknown REMOTE_ASSIST_PROVIDER: {name}')


__all__ = ['RemoteAssistProvider', 'ProviderUnavailable', 'get_provider']
