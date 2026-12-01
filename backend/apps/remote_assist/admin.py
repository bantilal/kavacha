from django.contrib import admin

from .models import AssistEvent, AssistSession


@admin.register(AssistSession)
class AssistSessionAdmin(admin.ModelAdmin):
    list_display = ('status', 'active_mode', 'installation', 'requested_by', 'started_at', 'stopped_at')
    list_filter = ('status', 'requested_mode', 'active_mode')
    readonly_fields = ('id', 'installation', 'requested_by', 'status', 'requested_mode', 'active_mode',
                       'reason', 'duration_minutes', 'consent_at', 'consent_version', 'accessibility_consent',
                       'provider', 'provider_room', 'provider_detail', 'started_at', 'expires_at',
                       'stopped_at', 'stop_reason', 'stopped_by', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AssistEvent)
class AssistEventAdmin(admin.ModelAdmin):
    list_display = ('event_type', 'session', 'actor', 'created_at')
    list_filter = ('event_type',)
    readonly_fields = ('id', 'session', 'event_type', 'actor', 'metadata', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
