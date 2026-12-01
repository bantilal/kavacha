"""Admin live-notification WebSocket. Auth via admin JWT (query param or first message)."""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken

from .notifications import GROUP


@database_sync_to_async
def _authenticate(token):
    if not token:
        return None
    try:
        access = AccessToken(token)
        user_id = access.get('user_id')
        if not user_id:
            return None
        user = get_user_model().objects.filter(id=user_id, is_active=True).first()
        if not user or user.role not in ('SUPER_ADMIN', 'ORG_ADMIN'):
            return None
        return user
    except Exception:
        return None


class AdminNotificationsConsumer(AsyncJsonWebsocketConsumer):
    """Rejects bad tokens without accepting the socket; broadcasts new alerts only."""

    async def connect(self):
        query = parse_qs(self.scope.get('query_string', b'').decode())
        token = (query.get('token') or [None])[0]
        if token:
            self.user = await _authenticate(token)
            if self.user is None:
                await self.close(code=4401)  # explicit bad token: reject immediately
                return
        elif 'first' in query.get('auth', []):
            # Explicit opt-in for first-message auth keeps the JWT out of the URL
            # (and out of dev-server access logs). Still unauthenticated until the frame arrives.
            self.user = None
            await self.accept()
            await self.send_json({'type': 'auth_required'})
            return
        else:
            # Missing credentials are rejected; there is no anonymous socket.
            await self.close(code=4401)
            return
        await self.channel_layer.group_add(GROUP, self.channel_name)
        await self.accept()
        await self.send_json({'type': 'connected'})

    async def receive_json(self, content, **kwargs):
        # First-message auth: {"type": "auth", "token": "..."} keeps the JWT out of
        # the URL (and therefore out of dev-server access logs). The token is never logged.
        if getattr(self, 'user', None) is None:
            token = None
            if isinstance(content, dict) and content.get('type') == 'auth':
                token = content.get('token')
            self.user = await _authenticate(token)
            if self.user is None:
                await self.send_json({'type': 'auth_failed'})
                await self.close(code=4401)
                return
            await self.channel_layer.group_add(GROUP, self.channel_name)
            await self.send_json({'type': 'connected'})

    async def alert_created(self, event):
        await self.send_json({'type': 'alert', 'alert': event['alert']})

    async def disconnect(self, code):
        if getattr(self, 'user', None) is not None:
            await self.channel_layer.group_discard(GROUP, self.channel_name)
