from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.serializers import FirstAdminSerializer, UserSerializer
from apps.audit.models import AuditLog
from apps.audit.services import record, snapshot
from apps.common.api import AuditedWritesMixin, LockOnWriteMixin
from apps.common.errors import Conflict
from apps.common.permissions import IsSuperAdmin
from apps.tenants.models import Tenant
from apps.tenants.serializers import TenantSerializer

TENANT_EXAMPLE = OpenApiExample(
    "Company", value={"name": "Initech", "slug": "initech"}, request_only=True
)


@extend_schema_view(
    create=extend_schema(examples=[TENANT_EXAMPLE]),
    update=extend_schema(examples=[TENANT_EXAMPLE]),
)
class TenantViewSet(
    LockOnWriteMixin,
    AuditedWritesMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Platform-level tenant management (Super Admin only).

    There is no delete: deactivating blocks all access and keeps the data and audit trail.
    """

    queryset = Tenant.objects.all()
    serializer_class = TenantSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["is_active"]
    search_fields = ["name", "slug"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def _set_active(self, is_active):
        tenant = self.get_object()
        before = snapshot(tenant)
        if tenant.is_active != is_active:
            tenant.is_active = is_active
            tenant.save(update_fields=["is_active", "updated_at"])
            record(
                self.request.user,
                AuditLog.Action.UPDATE,
                tenant,
                before=before,
                after=snapshot(tenant),
            )
        return Response(TenantSerializer(tenant).data)

    @extend_schema(request=None, responses=TenantSerializer)
    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return self._set_active(True)

    @extend_schema(request=None, responses=TenantSerializer)
    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        """Takes effect on the next request of every user in the tenant."""
        return self._set_active(False)

    @extend_schema(
        request=FirstAdminSerializer,
        responses={201: UserSerializer},
        examples=[
            OpenApiExample(
                "First admin",
                value={
                    "email": "admin@initech.test",
                    "full_name": "Initech Admin",
                    "password": "Str0ng-pass-99",
                },
                request_only=True,
            )
        ],
    )
    @action(detail=True, methods=["post"], url_path="first-admin")
    def first_admin(self, request, pk=None):
        """Create the tenant's first administrator. Refused once the tenant has one."""
        tenant = self.get_object()  # Locked, so two calls cannot both succeed.
        if User.objects.filter(tenant=tenant, role=User.Role.TENANT_ADMIN).exists():
            raise Conflict("This tenant already has an administrator.")
        serializer = FirstAdminSerializer(
            data=request.data, context={**self.get_serializer_context(), "tenant_id": tenant.pk}
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save(tenant=tenant, role=User.Role.TENANT_ADMIN)
        record(request.user, AuditLog.Action.CREATE, user, after=snapshot(user))
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
