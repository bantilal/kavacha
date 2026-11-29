from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role in ('SUPER_ADMIN', 'ORG_ADMIN'))


class IsReadOnlyStaff(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.role in ('SUPER_ADMIN', 'ORG_ADMIN'):
            return True
        if request.user.role == 'SUPPORT_AGENT' and request.method in ('GET', 'HEAD', 'OPTIONS'):
            return True
        return False


class IsAuditorOrAdminRead(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return False
        return request.user.role in ('SUPER_ADMIN', 'ORG_ADMIN', 'AUDITOR')
