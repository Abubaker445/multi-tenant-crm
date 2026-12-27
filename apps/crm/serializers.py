from rest_framework import serializers

from apps.accounts.models import User
from apps.common.api import RejectTenantFieldMixin, TenantRelatedField
from apps.crm.models import Customer, Lead


class CustomerSerializer(RejectTenantFieldMixin, serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "email",
            "phone",
            "company",
            "notes",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by"]

    def validate_email(self, value):
        value = value.lower()
        if value:
            tenant_id = self.context["request"].user.tenant_id
            clash = Customer.objects.filter(tenant_id=tenant_id, email=value)
            if self.instance:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError("A customer with this email already exists.")
        return value


class LeadSerializer(RejectTenantFieldMixin, serializers.ModelSerializer):
    customer = TenantRelatedField(queryset=Customer.objects.all(), required=False, allow_null=True)
    customer_name = serializers.CharField(source="customer.name", default=None, read_only=True)
    assigned_to = TenantRelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    assigned_to_name = serializers.CharField(
        source="assigned_to.full_name", default=None, read_only=True
    )

    class Meta:
        model = Lead
        fields = [
            "id",
            "title",
            "customer",
            "customer_name",
            "contact_name",
            "contact_email",
            "contact_phone",
            "source",
            "status",
            "estimated_value",
            "notes",
            "assigned_to",
            "assigned_to_name",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by"]
        extra_kwargs = {"estimated_value": {"min_value": 0}}

    def validate_assigned_to(self, value):
        # A lead may keep an assignee who was deactivated later, but not be given a new one.
        unchanged = self.instance and value and value.pk == self.instance.assigned_to_id
        if value and not value.is_active and not unchanged:
            raise serializers.ValidationError("This user is deactivated.")
        return value

    def validate_status(self, value):
        if self.instance is None:
            if value != Lead.Status.NEW:
                raise serializers.ValidationError("A lead starts with the status 'new'.")
        elif not self.instance.can_move_to(value):
            allowed = ", ".join(sorted(Lead.TRANSITIONS[self.instance.status])) or "none"
            raise serializers.ValidationError(
                f"Cannot move from '{self.instance.status}' to '{value}'. Allowed: {allowed}."
            )
        return value
