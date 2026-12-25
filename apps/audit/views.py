import django_filters as filters
from rest_framework import mixins, serializers, viewsets

from apps.audit.models import AuditLog
from apps.common.api import TenantQuerysetMixin
from apps.common.permissions import IsTenantAdmin


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_email",
            "action",
            "entity_type",
            "entity_id",
            "changes",
            "created_at",
        ]
        read_only_fields = fields


class AuditLogFilter(filters.FilterSet):
    action = filters.ChoiceFilter(choices=AuditLog.Action.choices)
    entity_type = filters.CharFilter()
    entity_id = filters.UUIDFilter()
    actor = filters.UUIDFilter(field_name="actor_id")
    created_after = filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lt")

    class Meta:
        model = AuditLog
        fields = []


class AuditLogViewSet(
    TenantQuerysetMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Read-only audit trail of the caller's tenant (Tenant Admin only)."""

    queryset = AuditLog.objects.select_related("actor")
    serializer_class = AuditLogSerializer
    permission_classes = [IsTenantAdmin]
    filterset_class = AuditLogFilter
    search_fields = ["entity_type", "actor__email"]
    ordering_fields = ["created_at"]
    ordering = ["-created_at"]
