"""Defaults for list endpoints. Loaded by the DRF settings, so it must not import viewsets."""

from rest_framework.filters import OrderingFilter
from rest_framework.pagination import PageNumberPagination


class DefaultPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class StableOrderingFilter(OrderingFilter):
    """Adds id as a tie-breaker so rows never repeat or vanish between pages."""

    def get_ordering(self, request, queryset, view):
        ordering = list(super().get_ordering(request, queryset, view) or [])
        return [*ordering, "id"]
