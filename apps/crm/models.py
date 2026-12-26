"""Customers and leads.

Every reference to another tenant-owned table is also backed by a composite foreign key
on (tenant_id, <reference>_id), added in migration 0002. PostgreSQL itself therefore
refuses a lead of tenant A that points at a customer or user of tenant B.
"""

from django.db import models
from django.db.models import Q

from apps.common.models import TenantOwnedModel


class Customer(TenantOwnedModel):
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    company = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True, max_length=5000)
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="+", db_index=False
    )

    AUDIT_FIELDS = ("name", "email", "phone", "company", "notes")

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="customer_tenant_id_key"),
            models.UniqueConstraint(
                fields=["tenant", "email"], condition=~Q(email=""), name="customer_email_per_tenant"
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "-created_at"], name="customer_tenant_created"),
            models.Index(fields=["tenant", "name"], name="customer_tenant_name"),
        ]

    def __str__(self):
        return self.name


class Lead(TenantOwnedModel):
    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUALIFIED = "qualified", "Qualified"
        WON = "won", "Won"
        LOST = "lost", "Lost"

    # Won is terminal; lost leads can be reopened to contacted.
    TRANSITIONS = {
        Status.NEW: {Status.CONTACTED, Status.LOST},
        Status.CONTACTED: {Status.QUALIFIED, Status.LOST},
        Status.QUALIFIED: {Status.WON, Status.LOST},
        Status.WON: set(),
        Status.LOST: {Status.CONTACTED},
    }

    title = models.CharField(max_length=200)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="leads",
        null=True,
        blank=True,
        db_index=False,
        help_text="Empty while the lead is not yet a customer.",
    )
    contact_name = models.CharField(max_length=200, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    source = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status, default=Status.NEW)
    estimated_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True, max_length=5000)
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
        db_index=False,
    )
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="+", db_index=False
    )

    AUDIT_FIELDS = (
        "title",
        "customer_id",
        "contact_name",
        "contact_email",
        "contact_phone",
        "source",
        "status",
        "estimated_value",
        "notes",
        "assigned_to_id",
    )

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                name="lead_status_valid",
                condition=Q(status__in=["new", "contacted", "qualified", "won", "lost"]),
            ),
            models.CheckConstraint(
                name="lead_value_not_negative",
                condition=Q(estimated_value__isnull=True) | Q(estimated_value__gte=0),
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "-created_at"], name="lead_tenant_created"),
            models.Index(fields=["tenant", "status", "-created_at"], name="lead_tenant_status"),
            models.Index(fields=["tenant", "customer"], name="lead_tenant_customer"),
            models.Index(fields=["tenant", "assigned_to"], name="lead_tenant_assigned"),
        ]

    def __str__(self):
        return self.title

    def can_move_to(self, status):
        return status == self.status or status in self.TRANSITIONS[self.status]
