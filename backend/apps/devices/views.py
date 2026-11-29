from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from apps.accounts.permissions import IsReadOnlyStaff
from apps.audit_logs.utils import write_audit_log
from .models import DeviceAssignment
from .serializers import DeviceAssignmentSerializer


def get_client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class DeviceAssignmentViewSet(viewsets.ModelViewSet):
    queryset = DeviceAssignment.objects.select_related('employee', 'created_by').all()
    serializer_class = DeviceAssignmentSerializer
    permission_classes = [IsReadOnlyStaff]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['device_label', 'employee__employee_code', 'employee__full_name', 'ownership_type', 'status', 'release_channel']
    ordering_fields = ['created_at', 'status', 'ownership_type', 'device_label']
    ordering = ['-created_at']
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_queryset(self):
        qs = super().get_queryset()
        status_param = self.request.query_params.get('status')
        ownership = self.request.query_params.get('ownership_type')
        employee = self.request.query_params.get('employee')
        if status_param:
            qs = qs.filter(status=status_param)
        if ownership:
            qs = qs.filter(ownership_type=ownership)
        if employee:
            qs = qs.filter(employee_id=employee)
        return qs

    def perform_create(self, serializer):
        with transaction.atomic():
            obj = serializer.save(created_by=self.request.user)
            write_audit_log(actor=self.request.user, action='DEVICE_ASSIGNMENT_CREATED', object_type='DeviceAssignment', object_id=obj.id, metadata={'employee': str(obj.employee_id), 'device_label': obj.device_label}, ip=get_client_ip(self.request))

    def perform_update(self, serializer):
        with transaction.atomic():
            obj = serializer.save()
            write_audit_log(actor=self.request.user, action='DEVICE_ASSIGNMENT_UPDATED', object_type='DeviceAssignment', object_id=obj.id, metadata={'status': obj.status}, ip=get_client_ip(self.request))

    @action(detail=True, methods=['get'], url_path='status')
    def status_detail(self, request, pk=None):
        obj = self.get_object()
        return Response({'id': str(obj.id), 'status': obj.status, 'employee': str(obj.employee_id), 'device_label': obj.device_label, 'updated_at': obj.updated_at})

    @action(detail=True, methods=['post'], url_path='revoke')
    def revoke(self, request, pk=None):
        obj = self.get_object()
        with transaction.atomic():
            obj.status = DeviceAssignment.Status.REVOKED
            obj.save(update_fields=['status', 'updated_at'])
            write_audit_log(actor=request.user, action='DEVICE_ASSIGNMENT_REVOKED', object_type='DeviceAssignment', object_id=obj.id, metadata={'employee': str(obj.employee_id)}, ip=get_client_ip(request))
        return Response(DeviceAssignmentSerializer(obj).data)
