import jwt
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework import exceptions
from .models import DeviceInstallation


class DevicePrincipal:
    is_authenticated = True
    is_anonymous = False
    def __init__(self, installation):
        self.installation = installation
        self.id = installation.id
        self.pk = installation.id


class DeviceJWTAuthentication(BaseAuthentication):
    keyword = b'bearer'

    def authenticate(self, request):
        auth = get_authorization_header(request).split()
        if not auth or auth[0].lower() != self.keyword:
            return None
        if len(auth) != 2:
            raise exceptions.AuthenticationFailed('Invalid token.')
        token = auth[1].decode('utf-8')
        try:
            payload = jwt.decode(token, getattr(settings,'DEVICE_JWT_SECRET',settings.SECRET_KEY), algorithms=['HS256'])
        except Exception:
            raise exceptions.AuthenticationFailed('Invalid token.')
        if payload.get('type') != 'device_access':
            return None
        inst_id = payload.get('installation_id')
        if not inst_id:
            raise exceptions.AuthenticationFailed('Invalid token.')
        try:
            inst = DeviceInstallation.objects.select_related('assignment','assignment__employee').get(id=inst_id)
        except DeviceInstallation.DoesNotExist:
            raise exceptions.AuthenticationFailed('Invalid token.')
        # reject revoked/suspended/inactive immediately
        if not inst.is_active or not inst.is_verified:
            raise exceptions.AuthenticationFailed('Device not active.')
        if inst.assignment.status in ('REVOKED','SUSPENDED'):
            raise exceptions.AuthenticationFailed('Device not active.')
        return (DevicePrincipal(inst), payload)


def issue_device_tokens(installation):
    now = timezone.now()
    access_exp = now + timedelta(minutes=int(getattr(settings,'DEVICE_ACCESS_MINUTES',15)))
    refresh_exp = now + timedelta(days=int(getattr(settings,'DEVICE_REFRESH_DAYS',30)))
    base = {'installation_id': str(installation.id), 'assignment_id': str(installation.assignment_id)}
    access = jwt.encode({**base, 'type': 'device_access', 'exp': access_exp, 'iat': now}, getattr(settings,'DEVICE_JWT_SECRET',settings.SECRET_KEY), algorithm='HS256')
    refresh = jwt.encode({**base, 'type': 'device_refresh', 'exp': refresh_exp, 'iat': now}, getattr(settings,'DEVICE_JWT_SECRET',settings.SECRET_KEY), algorithm='HS256')
    return {'access': access, 'refresh': refresh, 'access_expires_at': access_exp.isoformat(), 'refresh_expires_at': refresh_exp.isoformat()}
