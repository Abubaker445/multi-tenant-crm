"""Mandatory: no read, write or reference may cross a tenant boundary."""

import uuid

import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.common.api import TenantQuerysetMixin
from apps.crm.models import Customer, Lead
from config.urls import router

V1 = "/api/v1"


def targets(side):
    return {
        "customers": side.customer,
        "leads": side.lead,
        "users": side.employee,
    }


def test_every_registered_viewset_is_tenant_scoped():
    """Fails if someone adds an endpoint and forgets the tenant filter."""
    unscoped = {
        prefix for prefix, view, _ in router.registry if not issubclass(view, TenantQuerysetMixin)
    }
    assert unscoped == {"tenants"}  # Platform-level, Super Admin only.


@pytest.mark.parametrize("resource", ["customers", "leads", "users"])
@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_foreign_record_id_behaves_like_a_missing_one(a, b, resource, method):
    target = targets(b)[resource]
    before = type(target).objects.filter(pk=target.pk).values().get()

    foreign = getattr(a.as_admin, method)(f"{V1}/{resource}/{target.pk}/", {"name": "x"})
    missing = getattr(a.as_admin, method)(f"{V1}/{resource}/{uuid.uuid4()}/", {"name": "x"})

    # Users have no DELETE at all, for anyone.
    expected = 405 if (resource, method) == ("users", "delete") else 404
    assert foreign.status_code == missing.status_code == expected
    assert foreign.json() == missing.json()
    assert type(target).objects.filter(pk=target.pk).values().get() == before


@pytest.mark.parametrize("resource", ["customers", "leads", "users", "audit-logs"])
def test_lists_contain_only_own_records(a, b, resource):
    for side in (a, b):  # Give both tenants an audit entry.
        side.as_admin.patch(f"{V1}/customers/{side.customer.pk}/", {"notes": "changed"})
    model = {"customers": Customer, "leads": Lead, "users": User, "audit-logs": AuditLog}[resource]

    rows = a.as_admin.get(f"{V1}/{resource}/").json()["results"]

    own = {str(pk) for pk in model.objects.filter(tenant=a.tenant).values_list("pk", flat=True)}
    assert own and {str(row["id"]) for row in rows} == own


def test_foreign_audit_entry_is_hidden(a, b):
    b.as_admin.patch(f"{V1}/customers/{b.customer.pk}/", {"notes": "changed"})
    entry = AuditLog.objects.get(tenant=b.tenant)
    assert a.as_admin.get(f"{V1}/audit-logs/{entry.pk}/").status_code == 404


def test_search_does_not_reach_other_tenants(a, b):
    for resource in ("customers", "leads", "users"):
        assert a.as_admin.get(f"{V1}/{resource}/?search=beta").json()["count"] == 0


def test_filters_do_not_reveal_whether_a_foreign_id_exists(a, b):
    for name, foreign_id in (("customer", b.customer.pk), ("assigned_to", b.admin.pk)):
        foreign = a.as_admin.get(f"{V1}/leads/?{name}={foreign_id}")
        missing = a.as_admin.get(f"{V1}/leads/?{name}={uuid.uuid4()}")
        assert foreign.status_code == missing.status_code == 200
        assert foreign.json() == missing.json()


@pytest.mark.parametrize("field", ["tenant", "tenant_id"])
def test_payload_cannot_choose_the_tenant(a, b, field):
    foreign = {field: str(b.tenant.pk)}
    user = {"email": "n@x.test", "full_name": "N", "role": "employee", "password": "Str0ng-pass-99"}
    calls = [
        a.as_admin.post(f"{V1}/customers/", {"name": "x", **foreign}),
        a.as_admin.post(f"{V1}/leads/", {"title": "x", **foreign}),
        a.as_admin.post(f"{V1}/users/", {**user, **foreign}),
        a.as_admin.patch(f"{V1}/customers/{a.customer.pk}/", foreign),
        a.as_admin.patch(f"{V1}/leads/{a.lead.pk}/", foreign),
        a.as_admin.patch(f"{V1}/users/{a.employee.pk}/", foreign),
    ]
    for response in calls:
        assert response.status_code == 400
        assert field in response.json()["error"]["details"]
    for record in (a.customer, a.lead, a.employee):
        record.refresh_from_db()
        assert record.tenant_id == a.tenant.pk
    assert Customer.objects.filter(tenant=b.tenant).count() == 1


def test_tenant_in_header_or_query_is_ignored(a, b):
    response = a.as_admin.get(
        f"{V1}/customers/?tenant={b.tenant.pk}&tenant_id={b.tenant.pk}",
        HTTP_X_TENANT_ID=str(b.tenant.pk),
    )
    assert [row["id"] for row in response.json()["results"]] == [str(a.customer.pk)]


def test_lead_cannot_reference_foreign_records(a, b):
    for field, foreign_id in (("customer", b.customer.pk), ("assigned_to", b.employee.pk)):
        unknown = uuid.uuid4()
        for call in (
            lambda value, f=field: a.as_admin.post(f"{V1}/leads/", {"title": "x", f: str(value)}),
            lambda value, f=field: a.as_admin.patch(f"{V1}/leads/{a.lead.pk}/", {f: str(value)}),
        ):
            foreign, missing = call(foreign_id), call(unknown)
            assert foreign.status_code == missing.status_code == 400
            assert foreign.content.decode().replace(
                str(foreign_id), "ID"
            ) == missing.content.decode().replace(str(unknown), "ID")


def test_database_refuses_cross_tenant_references(a, b):
    """Bypasses the API: PostgreSQL enforces the rule even if application code is wrong."""
    attempts = [
        lambda: Lead.objects.create(
            tenant=a.tenant, title="x", customer=b.customer, created_by=a.admin
        ),
        lambda: Lead.objects.create(
            tenant=a.tenant, title="x", assigned_to=b.admin, created_by=a.admin
        ),
        lambda: Lead.objects.create(tenant=a.tenant, title="x", created_by=b.admin),
        lambda: Customer.objects.create(tenant=a.tenant, name="x", created_by=b.admin),
        lambda: Lead.objects.filter(pk=a.lead.pk).update(customer=b.customer),
        lambda: Customer.objects.filter(pk=a.customer.pk).update(tenant=b.tenant, email="z@z.zz"),
        lambda: AuditLog.objects.create(
            tenant=a.tenant,
            actor=b.admin,
            action="create",
            entity_type="lead",
            entity_id=a.lead.pk,
            changes={},
        ),
    ]
    for attempt in attempts:
        with pytest.raises(IntegrityError, match="same_tenant"), transaction.atomic():
            attempt()


def test_email_used_in_another_tenant_is_not_detectable(a, b):
    response = a.as_admin.post(
        f"{V1}/users/",
        {
            "email": b.employee.email,
            "full_name": "Same address",
            "role": "employee",
            "password": "Str0ng-pass-99",
        },
    )
    assert response.status_code == 201
    response = a.as_admin.post(f"{V1}/customers/", {"name": "x", "email": "only-b@example.test"})
    assert response.status_code == 201


def test_super_admin_has_no_access_to_tenant_data(a, root):
    for resource in ("customers", "leads", "users", "audit-logs"):
        assert root.client.get(f"{V1}/{resource}/").status_code == 403
    assert root.client.get(f"{V1}/customers/{a.customer.pk}/").status_code == 403
