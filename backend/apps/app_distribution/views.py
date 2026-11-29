from rest_framework.views import APIView
from rest_framework.response import Response
from apps.accounts.permissions import IsReadOnlyStaff
from apps.devices.models import DeviceAssignment
from apps.installation_events.models import InstallationEvent
from apps.device_enrollment.models import EnrollmentInvitation


class DistributionStatusView(APIView):
    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        rows = []
        qs = DeviceAssignment.objects.select_related('employee').all().order_by('-created_at')[:200]
        for a in qs:
            inv = EnrollmentInvitation.objects.filter(assignment=a).order_by('-created_at').first()
            events = set(InstallationEvent.objects.filter(assignment=a).values_list('event_type', flat=True))
            rows.append({
                'assignment_id': str(a.id),
                'employee': a.employee.full_name,
                'employee_code': a.employee.employee_code,
                'device_label': a.device_label,
                'invited': bool(inv) or InstallationEvent.EventType.INVITATION_CREATED in events,
                'link_opened': bool(inv and inv.link_opened_at) or InstallationEvent.EventType.LINK_OPENED in events,
                'downloaded': InstallationEvent.EventType.DOWNLOAD_AUTHORIZED in events or (inv.download_count > 0 if inv else False),
                'invitation_status': inv.status if inv else None,
            })
        return Response({'results': rows})
