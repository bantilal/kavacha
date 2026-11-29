from rest_framework import viewsets, mixins
from apps.accounts.permissions import IsAuditorOrAdminRead
from .models import AuditLog
from .serializers import AuditLogSerializer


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
