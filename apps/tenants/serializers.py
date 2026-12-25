from rest_framework import serializers

from apps.tenants.models import Tenant


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ["id", "name", "slug", "is_active", "created_at", "updated_at"]
        read_only_fields = ["is_active"]

    def to_internal_value(self, data):
        # Lower-case before the uniqueness check, so "Acme" and "acme" cannot coexist.
        if isinstance(data, dict) and isinstance(data.get("slug"), str):
            data = {**data, "slug": data["slug"].lower()}
        return super().to_internal_value(data)
