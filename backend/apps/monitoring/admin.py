from django.contrib import admin

from .models import ApprovedWorkApp, DataRequest, ForegroundUsage, MonitoringState


@admin.register(ApprovedWorkApp)
class ApprovedWorkAppAdmin(admin.ModelAdmin):
    list_display = ('label', 'package_name', 'is_active', 'updated_at')
    list_filter = ('is_active',)


@admin.register(MonitoringState)
class MonitoringStateAdmin(admin.ModelAdmin):
    list_display = ('installation', 'consent_active', 'paused', 'pause_until', 'last_usage_sync_at')
    list_filter = ('consent_active', 'paused')


@admin.register(ForegroundUsage)
class ForegroundUsageAdmin(admin.ModelAdmin):
    list_display = ('installation', 'approved_app', 'usage_date', 'foreground_seconds')
    list_filter = ('usage_date',)


@admin.register(DataRequest)
class DataRequestAdmin(admin.ModelAdmin):
    list_display = ('installation', 'request_type', 'status', 'created_at', 'resolved_at')
    list_filter = ('request_type', 'status')
