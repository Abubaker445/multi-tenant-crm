"""Two tenants, A and B, that mirror each other. Most tests act as A and target B."""

from types import SimpleNamespace

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.crm.models import Customer, Lead
from apps.tenants.models import Tenant

PASSWORD = "Corr3ct-horse-battery"


@pytest.fixture(autouse=True)
def _reset(settings, db):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    cache.clear()  # Throttle counters live in the cache.


def client_for(user):
    """A client with a real token, so every test goes through JWT authentication."""
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


def make_tenant(slug):
    tenant = Tenant.objects.create(name=slug.title(), slug=slug)
    admin = User.objects.create_user(
        f"admin@{slug}.test", PASSWORD, full_name="Admin", role="tenant_admin", tenant=tenant
    )
    employee = User.objects.create_user(
        f"employee@{slug}.test", PASSWORD, full_name="Employee", role="employee", tenant=tenant
    )
    customer = Customer.objects.create(
        tenant=tenant, name=f"{slug} customer", email="shared@example.test", created_by=admin
    )
    lead = Lead.objects.create(
        tenant=tenant, title=f"{slug} lead", customer=customer, created_by=admin
    )
    return SimpleNamespace(
        tenant=tenant,
        admin=admin,
        employee=employee,
        customer=customer,
        lead=lead,
        as_admin=client_for(admin),
        as_employee=client_for(employee),
    )


@pytest.fixture
def a(db):
    return make_tenant("alpha")


@pytest.fixture
def b(db):
    return make_tenant("beta")


@pytest.fixture
def root(db):
    user = User.objects.create_user(
        "root@platform.test", PASSWORD, full_name="Root", role="super_admin"
    )
    return SimpleNamespace(user=user, client=client_for(user))
