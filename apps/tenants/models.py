from django.db import models

from apps.common.models import BaseModel


class Tenant(BaseModel):
    name = models.CharField(max_length=200)
    slug = models.SlugField(
        max_length=63, unique=True, help_text="Identifies the company at login."
    )
    is_active = models.BooleanField(default=True)

    AUDIT_FIELDS = ("name", "slug", "is_active")

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name
