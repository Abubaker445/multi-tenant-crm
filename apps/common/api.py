"""Building blocks that every endpoint shares. Tenant isolation lives here."""

from django.db import models
from rest_framework import mixins, serializers, viewsets

from apps.audit.models import AuditLog
from apps.audit.services import record, snapshot


class RejectTenantFieldMixin:
    """Refuse a client-supplied tenant instead of silently ignoring it."""

    def to_internal_value(self, data):
        if isinstance(data, dict):
            errors = {
                key: ["The tenant is set by the server and cannot be supplied."]
                for key in ("tenant", "tenant_id")
                if key in data
            }
            if errors:
                raise serializers.ValidationError(errors)
        return super().to_internal_value(data)


class TenantRelatedField(serializers.PrimaryKeyRelatedField):
    """A foreign key that can only resolve to rows of the caller's own tenant.

    Another tenant's ID produces exactly the same error as an ID that does not exist.
    """

    def get_queryset(self):
        request = self.context.get("request")
        tenant_id = getattr(getattr(request, "user", None), "tenant_id", None)
        queryset = super().get_queryset()
        if tenant_id is None:
            return queryset.none()
        return queryset.filter(tenant_id=tenant_id)


class LockOnWriteMixin:
    """Lock the row for writes, so validation and audit see the state being changed.

    no_key keeps the lock compatible with foreign key checks. Otherwise two admins editing
    each other deadlock when their audit entries reference the row the other has locked.
    """

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        if self.detail and self.request.method not in ("GET", "HEAD", "OPTIONS"):
            queryset = queryset.select_for_update(of=("self",), no_key=True)
        return queryset


class AuditedWritesMixin:
    """Record create, update and delete in the transaction that makes the change."""

    def get_create_values(self):
        return {}

    def perform_create(self, serializer):
        instance = serializer.save(**self.get_create_values())
        record(self.request.user, AuditLog.Action.CREATE, instance, after=snapshot(instance))

    def perform_update(self, serializer):
        before = snapshot(serializer.instance)
        instance = serializer.save()
        record(
            self.request.user,
            AuditLog.Action.UPDATE,
            instance,
            before=before,
            after=snapshot(instance),
        )

    def perform_destroy(self, instance):
        before = snapshot(instance)
        entity_id = instance.pk
        instance.delete()
        instance.pk = entity_id  # Django clears it on delete; the audit entry needs it.
        record(self.request.user, AuditLog.Action.DELETE, instance, before=before)


class TenantQuerysetMixin:
    """The single place where tenant-owned rows are selected.

    The tenant comes from the user row loaded for this request, never from the URL,
    the body, a header or a JWT claim. With no tenant, nothing is visible.
    """

    queryset: models.QuerySet

    def get_queryset(self):
        tenant_id = getattr(self.request.user, "tenant_id", None)
        queryset = super().get_queryset()
        if tenant_id is None:
            return queryset.none()
        return queryset.filter(tenant_id=tenant_id)


class TenantModelViewSet(
    TenantQuerysetMixin,
    LockOnWriteMixin,
    AuditedWritesMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Tenant-scoped create, read and update.

    Where delete exists, add DestroyModelMixin after this class, not before it: otherwise
    its perform_destroy replaces the audited one.
    """

    def get_create_values(self):
        return {"tenant_id": self.request.user.tenant_id}
