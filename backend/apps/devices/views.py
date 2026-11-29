from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from django.utils import timezone
from apps.accounts.permissions import IsReadOnlyStaff, IsAdminRole
from apps.audit_logs.utils import write_audit_log
from apps.installation_events.models import InstallationEvent
from apps.device_enrollment.models import DeviceInstallation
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
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        obj = self.get_object()
        with transaction.atomic():
            obj.status = DeviceAssignment.Status.REVOKED
            obj.save(update_fields=['status', 'updated_at'])
            DeviceInstallation.objects.filter(assignment=obj).update(is_active=False, updated_at=timezone.now())
            InstallationEvent.objects.create(assignment=obj, event_type=InstallationEvent.EventType.ENROLLMENT_REJECTED, metadata={'reason':'revoked'})
            write_audit_log(actor=request.user, action='DEVICE_ASSIGNMENT_REVOKED', object_type='DeviceAssignment', object_id=obj.id, metadata={'employee': str(obj.employee_id)}, ip=get_client_ip(request))
        return Response(DeviceAssignmentSerializer(obj).data)

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        obj = self.get_object()
        inst = DeviceInstallation.objects.filter(assignment=obj, is_verified=True).order_by('-created_at').first()
        if not inst:
            return Response({'detail':'No verified installation.'}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            obj.status = DeviceAssignment.Status.ACTIVE
            obj.save(update_fields=['status','updated_at'])
            inst.is_active = True
            inst.save(update_fields=['is_active','updated_at'])
            InstallationEvent.objects.create(assignment=obj, event_type=InstallationEvent.EventType.ENROLLMENT_APPROVED, metadata={'installation_id':str(inst.id)})
            write_audit_log(actor=request.user, action='DEVICE_ASSIGNMENT_APPROVED', object_type='DeviceAssignment', object_id=obj.id, metadata={'installation_id':str(inst.id)}, ip=get_client_ip(request))
        return Response(DeviceAssignmentSerializer(obj).data)

    @action(detail=True, methods=['post'], url_path='reject')
    def reject(self, request, pk=None):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=status.HTTP_403_FORBIDDEN)
        obj = self.get_object()
        with transaction.atomic():
            obj.status = DeviceAssignment.Status.VERIFICATION_FAILED
            obj.save(update_fields=['status','updated_at'])
            DeviceInstallation.objects.filter(assignment=obj).update(is_active=False, updated_at=timezone.now())
            InstallationEvent.objects.create(assignment=obj, event_type=InstallationEvent.EventType.ENROLLMENT_REJECTED, metadata={'reason':'rejected'})
            write_audit_log(actor=request.user, action='DEVICE_ASSIGNMENT_REJECTED', object_type='DeviceAssignment', object_id=obj.id, metadata={}, ip=get_client_ip(request))
        return Response(DeviceAssignmentSerializer(obj).data)

    @action(detail=False, methods=['get'], url_path='pending-approvals')
    def pending_approvals(self, request):
        qs = self.get_queryset().filter(status=DeviceAssignment.Status.ADMIN_APPROVAL_PENDING)
        page = self.paginate_queryset(qs)
        ser = self.get_serializer(page or qs, many=True)
        if page is not None:
            return self.get_paginated_response(ser.data)
        return Response(ser.data)

    @action(detail=True, methods=['get'], url_path='timeline')
    def timeline(self, request, pk=None):
        obj = self.get_object()
        events = InstallationEvent.objects.filter(assignment=obj).order_by('created_at').values('id','event_type','metadata','created_at')
        return Response({'assignment': str(obj.id), 'status': obj.status, 'events': list(events)})
