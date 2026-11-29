from rest_framework.views import APIView
from rest_framework.response import Response
from apps.accounts.permissions import IsReadOnlyStaff
from apps.installation_events.services import distribution_rows


class DistributionStatusView(APIView):
    permission_classes = [IsReadOnlyStaff]

    def get(self, request):
        """A8 stage matrix from real events/heartbeats (never installs from download alone)."""
        return Response({'results': distribution_rows()})
