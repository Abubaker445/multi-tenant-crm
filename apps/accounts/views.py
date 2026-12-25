from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.models import User
from apps.accounts.serializers import (
    LoginSerializer,
    LogoutSerializer,
    MeSerializer,
    RefreshSerializer,
    TokenPairSerializer,
    UserSerializer,
)
from apps.audit.models import AuditLog
from apps.audit.services import record, snapshot
from apps.common.api import TenantModelViewSet
from apps.common.errors import Conflict
from apps.common.permissions import IsTenantAdmin
from apps.tenants.models import Tenant


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'  # Keeps failed logins at 401 instead of 403.

    @extend_schema(
        request=LoginSerializer,
        responses=TokenPairSerializer,
        examples=[
            OpenApiExample(
                "Super Admin (no tenant)",
                value={"email": "root@platform.test", "password": "Demo-pass-2468"},
                request_only=True,
            ),
            OpenApiExample(
                "Tenant user",
                value={
                    "tenant": "acme",
                    "email": "admin@acme.test",
                    "password": "Demo-pass-2468",
                },
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data)


class RefreshView(TokenRefreshView):
    """Exchange a refresh token for a new pair. The old refresh token stops working."""

    serializer_class = RefreshSerializer


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={204: None})
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
        except TokenError as exc:
            raise ValidationError({"refresh": ["Invalid or expired token."]}) from exc
        if token["user_id"] != str(request.user.pk):
            raise ValidationError({"refresh": ["Invalid or expired token."]})
        token.blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MeSerializer)
    def get(self, request):
        return Response(MeSerializer(request.user).data)


class UserViewSet(TenantModelViewSet):
    """Users of the caller's tenant (Tenant Admin only).

    There is no delete: set is_active to false. Past records and audit entries keep
    pointing at a real user.
    """

    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsTenantAdmin]
    filterset_fields = ["role", "is_active"]
    search_fields = ["full_name", "email"]
    ordering_fields = ["full_name", "email", "created_at"]
    ordering = ["full_name"]

    def perform_update(self, serializer):
        user = serializer.instance
        before = snapshot(user)
        role = serializer.validated_data.get("role", user.role)
        is_active = serializer.validated_data.get("is_active", user.is_active)
        was_admin = user.is_active and user.role == User.Role.TENANT_ADMIN
        if was_admin and not (is_active and role == User.Role.TENANT_ADMIN):
            self._require_another_admin(user)

        password_changed = "password" in serializer.validated_data
        user = serializer.save()
        record(
            self.request.user,
            AuditLog.Action.UPDATE,
            user,
            before=before,
            after=snapshot(user),
            # The fact is recorded, the value never is.
            extra={"password": {"changed": True}} if password_changed else None,
        )

    def _require_another_admin(self, user):
        # The tenant lock makes two admins demoting each other run one after the other.
        Tenant.objects.select_for_update(no_key=True).get(pk=user.tenant_id)
        others = User.objects.filter(
            tenant_id=user.tenant_id, role=User.Role.TENANT_ADMIN, is_active=True
        ).exclude(pk=user.pk)
        if not others.exists():
            raise Conflict("A tenant must keep at least one active administrator.")
