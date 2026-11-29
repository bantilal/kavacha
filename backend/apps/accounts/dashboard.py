from rest_framework.views import APIView
from rest_framework.response import Response
from apps.accounts.permissions import IsReadOnlyStaff
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment
from apps.security.models import SecurityAlert
from apps.installation_events.services import funnel_counts, recent_activity


class DashboardSummaryView(APIView):
    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        funnel = funnel_counts()
        return Response({
            'total_employees': Employee.objects.count(),
            'active_employees': Employee.objects.filter(status=Employee.Status.ACTIVE).count(),
            'invited_employees': Employee.objects.filter(status=Employee.Status.INVITED).count(),
            'pending_approval': DeviceAssignment.objects.filter(status=DeviceAssignment.Status.ADMIN_APPROVAL_PENDING).count(),
            'alerts': SecurityAlert.objects.filter(resolved_at__isnull=True).count(),
            'offline': DeviceAssignment.objects.filter(is_offline=True).count(),
            'funnel': funnel,
            'recent_activity': recent_activity(),
        })
