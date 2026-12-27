import django_filters as filters

from apps.audit.models import AuditLog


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
