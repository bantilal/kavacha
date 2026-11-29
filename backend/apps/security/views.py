from rest_framework import viewsets, filters
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from apps.accounts.permissions import IsReadOnlyStaff
from django.utils import timezone
from apps.accounts.permissions import IsAdminRole, IsReadOnlyStaff
from apps.audit_logs.utils import write_audit_log
from .models import SecurityAlert
from rest_framework import serializers


class SecurityAlertSerializer(serializers.ModelSerializer):
    assignment_label = serializers.CharField(source='assignment.device_label', read_only=True, default=None)
    employee_name = serializers.CharField(source='assignment.employee.full_name', read_only=True, default=None)
    class Meta:
        model = SecurityAlert
        fields = ['id','assignment','assignment_label','employee_name','alert_type','severity','details','resolved_by','resolved_at','created_at']
        read_only_fields = fields


class SecurityAlertViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SecurityAlert.objects.select_related('assignment','assignment__employee','resolved_by').all()
    serializer_class = SecurityAlertSerializer
    permission_classes = [IsReadOnlyStaff]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['alert_type','severity','assignment__employee__full_name','assignment__device_label']
    ordering_fields = ['created_at','severity']

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get('unresolved') == '1':
            qs = qs.filter(resolved_at__isnull=True)
        return qs

    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        if not IsAdminRole().has_permission(request, self):
            return Response({'detail':'Forbidden.'}, status=403)
        alert = self.get_object()
        if not alert.resolved_at:
            alert.resolved_at = timezone.now()
            alert.resolved_by = request.user
            alert.save(update_fields=['resolved_at','resolved_by'])
            write_audit_log(actor=request.user, action='SECURITY_ALERT_RESOLVED', object_type='SecurityAlert', object_id=alert.id, metadata={'alert_type':alert.alert_type}, ip=request.META.get('REMOTE_ADDR'))
        return Response(SecurityAlertSerializer(alert).data)


@api_view(['GET'])
@permission_classes([IsReadOnlyStaff])
def recent_alerts(request):
    """Polling fallback when the WebSocket drops."""
    qs = SecurityAlert.objects.select_related('assignment', 'assignment__employee').filter(resolved_at__isnull=True).order_by('-created_at')[:20]
    return Response({'results': SecurityAlertSerializer(qs, many=True).data})
