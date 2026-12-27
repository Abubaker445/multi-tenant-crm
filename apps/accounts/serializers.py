from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from apps.accounts.authentication import ensure_tenant_active
from apps.accounts.models import User
from apps.common.api import RejectTenantFieldMixin


class UserSerializer(RejectTenantFieldMixin, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    role = serializers.ChoiceField(
        choices=[
            (User.Role.TENANT_ADMIN.value, User.Role.TENANT_ADMIN.label),
            (User.Role.EMPLOYEE.value, User.Role.EMPLOYEE.label),
        ]
    )

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "is_active",
            "password",
            "created_at",
            "updated_at",
        ]

    def _tenant_id(self):
        return self.context.get("tenant_id") or self.context["request"].user.tenant_id

    def validate_email(self, value):
        value = value.lower()
        # Scope uniqueness check to the current tenant so emails in other tenants aren't leaked.
        clash = User.objects.filter(tenant_id=self._tenant_id(), email=value)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate(self, attrs):
        if "password" in attrs:
            candidate = User(
                email=attrs.get("email", getattr(self.instance, "email", "")),
                full_name=attrs.get("full_name", getattr(self.instance, "full_name", "")),
            )
            try:
                validate_password(attrs["password"], user=candidate)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        if password:
            instance.set_password(password)
        return super().update(instance, validated_data)


class FirstAdminSerializer(UserSerializer):
    """The role is fixed by the endpoint, so it is not part of the request."""

    role = None

    class Meta(UserSerializer.Meta):
        fields = ["email", "full_name", "password"]


class MeSerializer(serializers.ModelSerializer):
    tenant = serializers.CharField(source="tenant.slug", default=None, read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "tenant"]
        read_only_fields = fields


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)


class LoginSerializer(serializers.Serializer):
    tenant = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Tenant slug. Leave out for a Super Admin.",
    )
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(self.context.get("request"), **attrs)
        if user is None:
            raise AuthenticationFailed("Invalid credentials.", code="invalid_credentials")
        # Check tenant status after authenticating so unauthenticated callers can't probe tenants.
        ensure_tenant_active(user)
        refresh = RefreshToken.for_user(user)
        return {"access": str(refresh.access_token), "refresh": str(refresh)}


class RefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        token = self.token_class(attrs["refresh"])
        # Lock the user, so a token sent twice at once is rotated once. The parent class reads
        # the blacklist again after this, when the first request has committed.
        users = User.objects.select_related("tenant").select_for_update(of=("self",), no_key=True)
        user = users.filter(pk=token["user_id"]).first()
        if user is None:
            raise AuthenticationFailed("User not found.", code="user_not_found")
        ensure_tenant_active(user)
        if token.get(jwt_settings.REVOKE_TOKEN_CLAIM) != get_md5_hash_password(user.password):
            raise AuthenticationFailed("The password has been changed.", code="password_changed")
        return super().validate(attrs)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)
