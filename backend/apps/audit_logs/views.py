import csv
import io
import json

from django.utils import timezone
from rest_framework import viewsets, mixins
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.accounts.permissions import IsAuditorOrAdminRead
from apps.audit_logs.utils import write_audit_log
from .models import AuditLog
from .serializers import AuditLogSerializer


def _csv_safe(value):
    text = '' if value is None else str(value)
    return "'" + text if text[:1] in ('=', '+', '-', '@') else text


class AuditLogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = AuditLog.objects.select_related('actor').all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuditorOrAdminRead]
    filterset_fields = []
    search_fields = ['action', 'object_type', 'object_id', 'actor__email', 'ip']
    ordering_fields = ['created_at', 'action', 'object_type']

    def get_queryset(self):
        qs = super().get_queryset()
        actor = self.request.query_params.get('actor')
        action = self.request.query_params.get('action')
        object_type = self.request.query_params.get('object_type')
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if actor:
            qs = qs.filter(actor_id=actor)
        if action:
            qs = qs.filter(action__icontains=action)
        if object_type:
            qs = qs.filter(object_type__icontains=object_type)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        return qs

    @action(detail=False, methods=['get'])
    def export(self, request):
        """Append-only audit evidence as CSV. Never returns a secret value."""
        try:
            limit = min(max(int(request.query_params.get('limit', '10000')), 1), 10000)
        except (TypeError, ValueError):
            limit = 10000
        rows = list(self.get_queryset().order_by('-created_at')[:limit])
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(['id', 'created_at', 'actor_email', 'action', 'object_type', 'object_id', 'metadata', 'ip'])
        for entry in rows:
            writer.writerow([
                str(entry.id), entry.created_at.isoformat(), _csv_safe(entry.actor.email if entry.actor else ''),
                _csv_safe(entry.action), _csv_safe(entry.object_type), _csv_safe(entry.object_id),
                json.dumps(entry.metadata or {}, sort_keys=True, separators=(',', ':')), _csv_safe(entry.ip),
            ])
        write_audit_log(actor=request.user, action='AUDIT_EXPORTED', object_type='AuditLog',
                        object_id='', metadata={'exported': len(rows), 'limit': limit})
        response = Response(buffer.getvalue(), content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="kavach-audit-{timezone.now():%Y%m%d}.csv"'
        response['Cache-Control'] = 'no-store'
        return response
