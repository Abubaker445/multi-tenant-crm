from django.contrib.auth.hashers import make_password

from apps.accounts.models import User


class TenantBackend:
    """Finds a user by (tenant slug, email). An empty slug means a Super Admin."""

    def authenticate(self, request, tenant="", email=None, password=None):
        if not email or password is None:
            return None
        users = User.objects.select_related("tenant").filter(email=email.strip().lower())
        slug = (tenant or "").strip().lower()
        users = users.filter(tenant__slug=slug) if slug else users.filter(tenant__isnull=True)
        user = users.first()
        if user is None:
            make_password(password)  # Same cost as a real check, so timing reveals nothing.
            return None
        return user if user.check_password(password) and user.is_active else None

    def get_user(self, user_id):
        return User.objects.filter(pk=user_id).first()
