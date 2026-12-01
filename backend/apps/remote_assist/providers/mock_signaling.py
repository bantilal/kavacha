import uuid

from .base import RemoteAssistProvider


class MockSignaling(RemoteAssistProvider):
    """In-memory signaling stub. No LiveKit call, no media, no recording."""

    name = 'mock-signaling'

    def describe(self):
        return {
            'name': self.name,
            'label': 'MOCK provider',
            'real_media': False,
            'recording': False,
            'note': 'In-memory signaling only. No screen, camera, microphone or audio is captured.',
        }

    def create_room(self, *, session, mode):
        return {
            'room': f'mock-room-{uuid.uuid4().hex[:10]}',
            'token': None,
            'join_url': None,
            'detail': 'MOCK provider: signaling room recorded; no media connection was opened.',
        }
