from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny
from rest_framework.routers import DefaultRouter

from apps.accounts.views import LoginView, LogoutView, MeView, RefreshView, UserViewSet
from apps.audit.views import AuditLogViewSet
from apps.crm.views import CustomerViewSet, LeadViewSet
from apps.tenants.views import TenantViewSet

router = DefaultRouter()
router.include_root_view = False
router.register("tenants", TenantViewSet, basename="tenant")
router.register("users", UserViewSet, basename="user")
router.register("customers", CustomerViewSet, basename="customer")
router.register("leads", LeadViewSet, basename="lead")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

public = {"permission_classes": [AllowAny], "authentication_classes": []}

urlpatterns = [
    path("api/v1/auth/login/", LoginView.as_view(), name="login"),
    path("api/v1/auth/refresh/", RefreshView.as_view(), name="refresh"),
    path("api/v1/auth/logout/", LogoutView.as_view(), name="logout"),
    path("api/v1/auth/me/", MeView.as_view(), name="me"),
    path("api/v1/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(**public), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema", **public), name="docs"),
]

handler404 = "apps.common.exceptions.not_found"
handler500 = "apps.common.exceptions.server_error"
