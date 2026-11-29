from rest_framework import serializers
from apps.employees.models import Employee
from .models import DeviceAssignment


class DeviceAssignmentSerializer(serializers.ModelSerializer):
    employee_code = serializers.CharField(source='employee.employee_code', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    created_by_email = serializers.CharField(source='created_by.email', read_only=True, default=None)

    class Meta:
        model = DeviceAssignment
        fields = ['id', 'employee', 'employee_code', 'employee_name', 'ownership_type', 'device_label', 'release_channel', 'min_app_version', 'status', 'requires_admin_approval', 'allow_multiple_devices', 'created_by', 'created_by_email', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_by', 'created_by_email', 'created_at', 'updated_at']
