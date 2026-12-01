"""Remote assist provider boundary.

No provider in this repository captures screens, keystrokes, camera or microphone,
and no provider can start or record a session without fresh employee consent.
"""
from abc import ABC, abstractmethod


class ProviderUnavailable(Exception):
    """Raised when a real provider is not configured or cannot create a room."""


class RemoteAssistProvider(ABC):
    name = 'base'

    @abstractmethod
    def describe(self):
        """Return non-sensitive provider status for the admin UI."""

    @abstractmethod
    def create_room(self, *, session, mode):
        """Return room details or refuse. Never returns a real token from a stub."""
