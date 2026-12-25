from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q

from apps.common.models import BaseModel


class UserManager(BaseUserManager):
    def create_user(self, email, password, **fields):
        user = self.model(email=email.strip().lower(), **fields)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser, BaseModel):
    class Role(models.TextChoices):
        SUPER_ADMIN = "super_admin", "Super Admin"
        TENANT_ADMIN = "tenant_admin", "Tenant Admin"
        EMPLOYEE = "employee", "Employee"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="users",
        null=True,
        blank=True,
        db_index=False,
        help_text="Null only for Super Admins.",
    )
    email = models.EmailField(help_text="Stored in lower case. Unique within a tenant.")
    full_name = models.CharField(max_length=200)
    role = models.CharField(max_length=20, choices=Role)
    is_active = models.BooleanField(default=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    AUDIT_FIELDS = ("email", "full_name", "role", "is_active")

    class Meta:
        ordering = ["full_name", "id"]
        constraints = [
            models.CheckConstraint(
                name="user_tenant_matches_role",
                condition=Q(role="super_admin", tenant__isnull=True)
                | Q(role__in=["tenant_admin", "employee"], tenant__isnull=False),
            ),
            models.UniqueConstraint(fields=["tenant", "email"], name="user_email_per_tenant"),
            models.UniqueConstraint(
                fields=["email"], condition=Q(tenant__isnull=True), name="user_email_super_admin"
            ),
            # Target of the composite foreign keys in crm and audit.
            models.UniqueConstraint(fields=["tenant", "id"], name="user_tenant_id_key"),
        ]

    def __str__(self):
        return self.email
