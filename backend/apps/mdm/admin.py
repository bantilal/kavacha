from django.contrib import admin

from .models import MdmCommand


@admin.register(MdmCommand)
class MdmCommandAdmin(admin.ModelAdmin):
    list_display = ('action', 'status', 'provider', 'installation', 'requested_by', 'created_at')
    list_filter = ('action', 'status', 'provider')
    readonly_fields = ('id', 'installation', 'action', 'reason', 'status', 'provider',
                       'provider_command_id', 'detail', 'requested_by', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
