from django.core.serializers.json import DjangoJSONEncoder
from django.db import models


class AuditLog(models.Model):
    """Append-only. A trigger (migration 0002) rejects UPDATE and DELETE in the database."""

    class Action(models.TextChoices):
        CREATE = "create", "Create"
        UPDATE = "update", "Update"
        DELETE = "delete", "Delete"

    id = models.BigAutoField(primary_key=True)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        db_index=False,
        help_text="The actor's tenant. Null for actions by a Super Admin.",
    )
    actor = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="+", db_index=False
    )
    action = models.CharField(max_length=10, choices=Action)
    entity_type = models.CharField(max_length=50)
    entity_id = models.UUIDField()
    changes = models.JSONField(
        encoder=DjangoJSONEncoder, help_text='{"field": {"old": ..., "new": ...}}'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["tenant", "-created_at"], name="audit_tenant_created"),
            models.Index(fields=["tenant", "entity_type", "entity_id"], name="audit_tenant_entity"),
        ]

    def __str__(self):
        return f"{self.action} {self.entity_type} {self.entity_id}"
