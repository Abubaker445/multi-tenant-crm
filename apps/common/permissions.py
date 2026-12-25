from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, "role", None) == User.Role.SUPER_ADMIN


class IsTenantAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return getattr(user, "role", None) == User.Role.TENANT_ADMIN and user.tenant_id is not None


class IsTenantMember(BasePermission):
    """Tenant Admin or Employee. Super Admin is a platform role and is excluded."""

    def has_permission(self, request, view):
        user = request.user
        return (
            getattr(user, "role", None) in (User.Role.TENANT_ADMIN, User.Role.EMPLOYEE)
            and user.tenant_id is not None
        )
