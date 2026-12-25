"""Mandatory: the role matrix, plus the rules around administrators."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection

from apps.accounts.models import User

V1 = "/api/v1"
NEW_USER = {
    "email": "new@example.test",
    "full_name": "New User",
    "role": "employee",
    "password": "Str0ng-pass-99",
}


@pytest.mark.parametrize(
    ("method", "path", "body", "super_admin", "tenant_admin", "employee"),
    [
        ("get", "tenants/", None, 200, 403, 403),
        ("post", "tenants/", {"name": "N", "slug": "n"}, 201, 403, 403),
        ("patch", "tenants/{tenant}/", {"name": "N"}, 200, 403, 403),
        ("post", "tenants/{tenant}/deactivate/", None, 200, 403, 403),
        ("post", "tenants/{tenant}/activate/", None, 200, 403, 403),
        ("post", "tenants/{tenant}/first-admin/", NEW_USER, 409, 403, 403),
        ("get", "users/", None, 403, 200, 403),
        ("post", "users/", NEW_USER, 403, 201, 403),
        ("patch", "users/{employee}/", {"full_name": "N"}, 403, 200, 403),
        ("get", "customers/", None, 403, 200, 200),
        ("post", "customers/", {"name": "N"}, 403, 201, 201),
        ("patch", "customers/{customer}/", {"name": "N"}, 403, 200, 200),
        ("delete", "customers/{free_customer}/", None, 403, 204, 403),
        ("get", "leads/", None, 403, 200, 200),
        ("post", "leads/", {"title": "N"}, 403, 201, 201),
        ("patch", "leads/{lead}/", {"title": "N"}, 403, 200, 200),
        ("delete", "leads/{lead}/", None, 403, 204, 204),
        ("get", "audit-logs/", None, 403, 200, 403),
    ],
)
@pytest.mark.parametrize("role", ["super_admin", "tenant_admin", "employee"])
def test_role_matrix(a, root, method, path, body, super_admin, tenant_admin, employee, role):
    from apps.crm.models import Customer

    free = Customer.objects.create(tenant=a.tenant, name="No leads", created_by=a.admin)
    url = f"{V1}/" + path.format(
        tenant=a.tenant.pk,
        employee=a.employee.pk,
        customer=a.customer.pk,
        free_customer=free.pk,
        lead=a.lead.pk,
    )
    clients = {
        "super_admin": root.client,
        "tenant_admin": a.as_admin,
        "employee": a.as_employee,
    }
    expected = {"super_admin": super_admin, "tenant_admin": tenant_admin, "employee": employee}
    response = getattr(clients[role], method)(url, body)
    assert response.status_code == expected[role], response.content


def test_employee_cannot_promote_themselves(a):
    response = a.as_employee.patch(f"{V1}/users/{a.employee.pk}/", {"role": "tenant_admin"})
    assert response.status_code == 403
    a.employee.refresh_from_db()
    assert a.employee.role == "employee"


def test_tenant_admin_cannot_create_a_super_admin(a):
    assert a.as_admin.post(f"{V1}/users/", {**NEW_USER, "role": "super_admin"}).status_code == 400
    url = f"{V1}/users/{a.admin.pk}/"
    assert a.as_admin.patch(url, {"role": "super_admin"}).status_code == 400


def test_last_active_admin_is_protected(a):
    url = f"{V1}/users/{a.admin.pk}/"
    assert a.as_admin.patch(url, {"role": "employee"}).status_code == 409
    assert a.as_admin.patch(url, {"is_active": False}).status_code == 409

    a.as_admin.patch(f"{V1}/users/{a.employee.pk}/", {"role": "tenant_admin"})
    assert a.as_admin.patch(url, {"role": "employee"}).status_code == 200


@pytest.mark.django_db(transaction=True)
def test_two_admins_demoting_each_other_at_once(a):
    """One succeeds and one is refused; no deadlock and never a tenant without an admin."""
    a.employee.role = "tenant_admin"
    a.employee.save()

    def demote(client, target):
        try:
            return client.patch(f"{V1}/users/{target.pk}/", {"role": "employee"}).status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(2) as pool:
        jobs = [
            pool.submit(demote, a.as_admin, a.employee),
            pool.submit(demote, a.as_employee, a.admin),
        ]
        codes = sorted(job.result() for job in jobs)

    # 403: the second request started after the first had already demoted its sender.
    assert codes in ([200, 409], [200, 403])
    assert User.objects.filter(tenant=a.tenant, role="tenant_admin").count() == 1


def test_first_admin_bootstrap(root):
    tenant = root.client.post(f"{V1}/tenants/", {"name": "Gamma", "slug": "Gamma"}).json()
    assert tenant["slug"] == "gamma"
    url = f"{V1}/tenants/{tenant['id']}/first-admin/"
    assert root.client.post(url, {**NEW_USER, "password": "123"}).status_code == 400

    response = root.client.post(url, {**NEW_USER, "role": "employee"})  # Role is ignored.
    assert response.status_code == 201
    assert response.json()["role"] == "tenant_admin"
    assert "password" not in response.json()
    assert str(User.objects.get(email=NEW_USER["email"]).tenant_id) == tenant["id"]
    assert root.client.post(url, {**NEW_USER, "email": "two@example.test"}).status_code == 409


def test_tenant_slug_is_unique_whatever_the_case(a, root):
    response = root.client.post(f"{V1}/tenants/", {"name": "Copy", "slug": "ALPHA"})
    assert response.status_code == 400
