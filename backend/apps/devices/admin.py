from django.contrib import admin
from .models import DeviceAssignment

@admin.register(DeviceAssignment)
class DeviceAssignmentAdmin(admin.ModelAdmin):
    list_display = ('device_label', 'employee', 'ownership_type', 'status', 'release_channel')
    list_filter = ('ownership_type', 'status', 'release_channel')
    search_fields = ('device_label', 'employee__employee_code', 'employee__full_name')
