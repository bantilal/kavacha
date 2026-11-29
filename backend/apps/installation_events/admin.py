from django.contrib import admin
from .models import InstallationEvent
@admin.register(InstallationEvent)
class InstallationEventAdmin(admin.ModelAdmin):
    list_display = ('created_at','assignment','event_type')
    readonly_fields = ('id','assignment','event_type','metadata','created_at')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
