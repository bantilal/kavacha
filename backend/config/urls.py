from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse


def health(request):
    return JsonResponse({'status': 'ok'})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('health/', health),
    path('api/v1/health/', health),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/admin/', include('apps.employees.urls')),
    path('api/v1/admin/', include('apps.devices.urls')),
    path('api/v1/admin/', include('apps.audit_logs.urls')),
    path('api/v1/admin/', include('apps.accounts.admin_urls')),
    path('api/v1/admin/', include('apps.app_releases.urls')),
    path('api/v1/admin/', include('apps.device_enrollment.urls')),
    path('api/v1/admin/', include('apps.app_distribution.urls')),
    path('api/v1/admin/', include('apps.security.urls')),
    path('api/v1/admin/', include('apps.app_releases.admin_update_urls')),
    path('api/v1/admin/', include('apps.monitoring.admin_urls')),
    path('api/v1/admin/', include('apps.mdm.admin_urls')),
    path('api/v1/admin/', include('apps.remote_assist.admin_urls')),
    path('api/v1/admin/pilot/', include('apps.pilot.urls')),
    path('api/v1/enrollment/', include('apps.device_enrollment.public_urls')),
    path('api/v1/devices/', include('apps.device_enrollment.device_urls')),
    path('api/v1/devices/', include('apps.monitoring.device_urls')),
    path('api/v1/devices/', include('apps.remote_assist.device_urls')),
    path('api/v1/', include('apps.app_releases.update_urls')),
    path('api/v1/', include('apps.app_releases.urls')),
]
