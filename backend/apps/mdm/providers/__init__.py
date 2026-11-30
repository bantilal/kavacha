from django.conf import settings

from .amapi_stub import AmapiStubProvider
from .base import MdmProvider, ProviderUnavailable
from .mock import MockMdmProvider

_MOCK = MockMdmProvider()


def get_provider() -> MdmProvider:
    """Return the configured provider. Defaults to the safe in-memory mock."""
    name = str(getattr(settings, 'MDM_PROVIDER', 'mock') or 'mock').lower()
    if name == 'mock':
        return _MOCK
    if name in {'amapi', 'amapi-stub', 'stub'}:
        return AmapiStubProvider()
    raise ProviderUnavailable(f'Unknown MDM_PROVIDER: {name}')


__all__ = ['MdmProvider', 'ProviderUnavailable', 'get_provider']
