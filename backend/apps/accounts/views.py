from django.contrib.auth import get_user_model
from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from apps.audit_logs.utils import write_audit_log
from .serializers import LoginSerializer, UserSerializer

User = get_user_model()


def get_client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            # generic error, audit failed attempt if email exists
            email = request.data.get('email', '')
            write_audit_log(
                actor=None,
                action='LOGIN_FAILED',
                object_type='User',
                object_id=email,
                metadata={'email': email},
                ip=get_client_ip(request),
            )
            return Response({'detail': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)
        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)
        write_audit_log(
            actor=user,
            action='LOGIN_SUCCESS',
            object_type='User',
            object_id=str(user.id),
            metadata={'email': user.email},
            ip=get_client_ip(request),
        )
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user).data,
        })


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class LogoutView(APIView):
    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response({'detail': 'Refresh token required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception:
            return Response({'detail': 'Invalid token.'}, status=status.HTTP_400_BAD_REQUEST)
        write_audit_log(
            actor=request.user,
            action='LOGOUT',
            object_type='User',
            object_id=str(request.user.id),
            metadata={},
            ip=get_client_ip(request),
        )
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)
