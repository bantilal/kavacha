"""Provider boundary for mobile device management.

Only the mock provider performs work in development. The AMAPI class is a stub:
it refuses every command until a real vendor/tenant is chosen and configured.
No provider may ever log credentials or device identifiers beyond the audit record.
"""
from abc import ABC, abstractmethod


class ProviderUnavailable(Exception):
    """Raised when a provider is not configured or cannot fulfil a command."""


class MdmProvider(ABC):
    name = 'base'

    @abstractmethod
    def describe(self):
        """Return a non-sensitive provider description for the admin UI."""

    @abstractmethod
    def get_device_state(self, installation):
        """Return {'managed': bool, 'compliance': str, 'note': str}."""

    @abstractmethod
    def issue_command(self, *, installation, action, reason, requested_by):
        """Return {'provider_command_id': str, 'status': str, 'detail': str}."""
