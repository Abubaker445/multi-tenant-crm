from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.accounts.models import User
from apps.common.errors import TenantInactive


def ensure_tenant_active(user):
    if user.tenant_id is not None and not user.tenant.is_active:
        raise TenantInactive()


class TenantJWTAuthentication(JWTAuthentication):
    """Checks the token, then loads the user, role and tenant from the database.

    The token only says who the caller is. Role, tenant and active state are read on every
    request, so a demotion or deactivation takes effect before the token expires.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user_model = _UserWithTenant

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        ensure_tenant_active(user)
        return user


class _UserWithTenant:
    """Lets the parent class fetch the user and tenant in one query."""

    DoesNotExist = User.DoesNotExist
    objects = User.objects.select_related("tenant")
