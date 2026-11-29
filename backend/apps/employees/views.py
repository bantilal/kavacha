from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from apps.accounts.permissions import IsReadOnlyStaff
from apps.audit_logs.utils import write_audit_log
from .models import Employee
from .serializers import EmployeeSerializer


def get_client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.select_related('created_by').all()
    serializer_class = EmployeeSerializer
    permission_classes = [IsReadOnlyStaff]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['employee_code', 'full_name', 'email', 'phone', 'team', 'status']
    ordering_fields = ['created_at', 'full_name', 'employee_code', 'status', 'team']
    ordering = ['-created_at']

    def get_queryset(self):
        qs = super().get_queryset()
        status_param = self.request.query_params.get('status')
        team = self.request.query_params.get('team')
        if status_param:
            qs = qs.filter(status=status_param)
        if team:
            qs = qs.filter(team__icontains=team)
        return qs

    def perform_create(self, serializer):
        with transaction.atomic():
            employee = serializer.save(created_by=self.request.user)
            write_audit_log(actor=self.request.user, action='EMPLOYEE_CREATED', object_type='Employee', object_id=employee.id, metadata={'employee_code': employee.employee_code, 'email': employee.email}, ip=get_client_ip(self.request))

    def perform_update(self, serializer):
        with transaction.atomic():
            employee = serializer.save()
            write_audit_log(actor=self.request.user, action='EMPLOYEE_UPDATED', object_type='Employee', object_id=employee.id, metadata={'employee_code': employee.employee_code}, ip=get_client_ip(self.request))

    def destroy(self, request, *args, **kwargs):
        return Response({'detail': 'Hard delete not allowed. Use suspend.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    @action(detail=True, methods=['post'], url_path='suspend')
    def suspend(self, request, pk=None):
        employee = self.get_object()
        with transaction.atomic():
            employee.status = Employee.Status.SUSPENDED
            employee.save(update_fields=['status', 'updated_at'])
            write_audit_log(actor=request.user, action='EMPLOYEE_SUSPENDED', object_type='Employee', object_id=employee.id, metadata={'employee_code': employee.employee_code}, ip=get_client_ip(request))
        return Response(EmployeeSerializer(employee).data)

    @action(detail=True, methods=['post'], url_path='activate')
    def activate(self, request, pk=None):
        employee = self.get_object()
        with transaction.atomic():
            employee.status = Employee.Status.ACTIVE
            employee.save(update_fields=['status', 'updated_at'])
            write_audit_log(actor=request.user, action='EMPLOYEE_ACTIVATED', object_type='Employee', object_id=employee.id, metadata={'employee_code': employee.employee_code}, ip=get_client_ip(request))
        return Response(EmployeeSerializer(employee).data)
