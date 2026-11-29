from rest_framework.views import APIView
from rest_framework.response import Response
from apps.accounts.permissions import IsReadOnlyStaff
from apps.employees.models import Employee
from apps.devices.models import DeviceAssignment


class DashboardSummaryView(APIView):
    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        return Response({
            'total_employees': Employee.objects.count(),
            'active_employees': Employee.objects.filter(status=Employee.Status.ACTIVE).count(),
            'invited_employees': Employee.objects.filter(status=Employee.Status.INVITED).count(),
            'pending_approval': DeviceAssignment.objects.filter(status=DeviceAssignment.Status.PENDING).count(),
            'alerts': 0,
        })
