from rest_framework import mixins

from apps.common.api import TenantModelViewSet
from apps.common.permissions import IsTenantAdmin, IsTenantMember
from apps.crm.filters import CustomerFilter, LeadFilter
from apps.crm.models import Customer, Lead
from apps.crm.serializers import CustomerSerializer, LeadSerializer


class CrmViewSet(TenantModelViewSet, mixins.DestroyModelMixin):
    permission_classes = [IsTenantMember]

    def get_create_values(self):
        return {**super().get_create_values(), "created_by": self.request.user}


class CustomerViewSet(CrmViewSet):
    """Customers of the caller's tenant. Only a Tenant Admin may delete."""

    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    filterset_class = CustomerFilter
    search_fields = ["name", "email", "phone", "company"]
    ordering_fields = ["name", "created_at", "updated_at"]
    ordering = ["-created_at"]

    def get_permissions(self):
        if self.action == "destroy":
            return [IsTenantAdmin()]
        return super().get_permissions()


class LeadViewSet(CrmViewSet):
    """Leads of the caller's tenant.

    Status moves new > contacted > qualified > won. Any open lead can be lost, and a
    lost lead can go back to contacted. Change it with PATCH {"status": "..."}.
    """

    queryset = Lead.objects.select_related("customer", "assigned_to")
    serializer_class = LeadSerializer
    filterset_class = LeadFilter
    search_fields = ["title", "contact_name", "contact_email", "customer__name"]
    ordering_fields = ["title", "status", "estimated_value", "created_at", "updated_at"]
    ordering = ["-created_at"]
