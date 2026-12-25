"""Foreign keys are filtered by plain UUID on purpose.

A model-choice filter would look the ID up across all tenants and answer differently for
"exists in another tenant" and "does not exist", which tells the caller which IDs are real.
"""

import django_filters as filters

from apps.crm.models import Customer, Lead


class CustomerFilter(filters.FilterSet):
    company = filters.CharFilter(lookup_expr="icontains")
    created_after = filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lt")

    class Meta:
        model = Customer
        fields = []


class LeadFilter(filters.FilterSet):
    status = filters.MultipleChoiceFilter(choices=Lead.Status.choices)
    source = filters.CharFilter(lookup_expr="iexact")
    customer = filters.UUIDFilter(field_name="customer_id")
    assigned_to = filters.UUIDFilter(field_name="assigned_to_id")
    min_value = filters.NumberFilter(field_name="estimated_value", lookup_expr="gte")
    max_value = filters.NumberFilter(field_name="estimated_value", lookup_expr="lte")
    created_after = filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lt")

    class Meta:
        model = Lead
        fields = []
