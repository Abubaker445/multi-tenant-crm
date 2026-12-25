import uuid

from django.db import models


class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Fields copied into audit entries. Never list secrets here.
    AUDIT_FIELDS: tuple[str, ...] = ()

    class Meta:
        abstract = True


class TenantOwnedModel(BaseModel):
    """A row that belongs to exactly one tenant.

    Subclasses must declare UNIQUE (tenant, id) if other tenant-owned tables reference
    them, so those references can use a composite (tenant_id, x_id) foreign key.
    """

    # The composite indexes on each table start with tenant, so a separate one is redundant.
    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.PROTECT, related_name="+", db_index=False
    )

    class Meta:
        abstract = True
