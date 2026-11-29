from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'actor', 'action', 'object_type', 'object_id', 'ip')
    readonly_fields = ('id', 'actor', 'action', 'object_type', 'object_id', 'metadata', 'ip', 'created_at')
    search_fields = ('action', 'object_type', 'object_id', 'actor__email')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
