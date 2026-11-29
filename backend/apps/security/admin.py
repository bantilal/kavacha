from django.contrib import admin
from .models import SecurityAlert
@admin.register(SecurityAlert)
class SecurityAlertAdmin(admin.ModelAdmin):
    list_display = ('created_at','alert_type','severity','assignment','resolved_at')
    list_filter = ('severity','alert_type')
