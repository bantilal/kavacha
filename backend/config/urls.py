from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse


def health(request):
    return JsonResponse({'status': 'ok'})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/health/', health),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/admin/', include('apps.employees.urls')),
    path('api/v1/admin/', include('apps.devices.urls')),
    path('api/v1/admin/', include('apps.audit_logs.urls')),
    path('api/v1/admin/', include('apps.accounts.admin_urls')),
]
