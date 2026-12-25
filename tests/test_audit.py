import pytest
from django.db import IntegrityError, transaction

from apps.audit.models import AuditLog

V1 = "/api/v1"


def test_create_update_delete_are_recorded(a):
    created = a.as_employee.post(f"{V1}/customers/", {"name": "Old"}).json()
    url = f"{V1}/customers/{created['id']}/"
    a.as_employee.patch(url, {"name": "New"})
    a.as_admin.delete(url)

    rows = a.as_admin.get(f"{V1}/audit-logs/?entity_id={created['id']}").json()["results"]
    assert [(r["action"], r["actor_email"]) for r in rows] == [
        ("delete", a.admin.email),
        ("update", a.employee.email),
        ("create", a.employee.email),
    ]
    assert rows[1]["changes"] == {"name": {"old": "Old", "new": "New"}}
    assert rows[0]["changes"]["name"] == {"old": "New", "new": None}


def test_lead_and_user_changes_are_recorded_without_secrets(a):
    a.as_admin.patch(f"{V1}/leads/{a.lead.pk}/", {"status": "contacted"})
    a.as_admin.patch(f"{V1}/users/{a.employee.pk}/", {"password": "Another-pass-77"})
    a.employee.refresh_from_db()

    user_entry, lead_entry = AuditLog.objects.all()
    assert lead_entry.changes == {"status": {"old": "new", "new": "contacted"}}
    assert user_entry.changes == {"password": {"changed": True}}


def test_no_entry_when_nothing_changed_or_the_request_failed(a):
    a.as_admin.patch(f"{V1}/customers/{a.customer.pk}/", {"name": a.customer.name})
    a.as_admin.patch(f"{V1}/customers/{a.customer.pk}/", {"name": ""})
    a.as_admin.delete(f"{V1}/customers/{a.customer.pk}/")  # 409: it has a lead.
    assert not AuditLog.objects.exists()


def test_change_is_rolled_back_if_the_audit_entry_fails(a, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("audit storage failed")

    monkeypatch.setattr(AuditLog.objects, "create", fail)
    a.as_admin.raise_request_exception = False
    response = a.as_admin.patch(f"{V1}/customers/{a.customer.pk}/", {"name": "Unaudited"})
    assert response.status_code == 500
    assert "audit storage" not in response.content.decode()
    a.customer.refresh_from_db()
    assert a.customer.name == "alpha customer"


def test_platform_actions_are_recorded_outside_the_tenant(a, root):
    root.client.post(f"{V1}/tenants/{a.tenant.pk}/deactivate/")
    entry = AuditLog.objects.get()
    assert entry.tenant_id is None
    assert entry.actor == root.user
    assert entry.changes == {"is_active": {"old": True, "new": False}}


def test_audit_log_is_append_only(a):
    a.as_admin.patch(f"{V1}/customers/{a.customer.pk}/", {"name": "x"})
    entry = AuditLog.objects.get()
    for method in ("put", "patch", "delete"):
        assert getattr(a.as_admin, method)(f"{V1}/audit-logs/{entry.pk}/").status_code == 405
    for attempt in (
        lambda: AuditLog.objects.filter(pk=entry.pk).update(action="delete"),
        lambda: AuditLog.objects.filter(pk=entry.pk).delete(),
    ):
        with pytest.raises(IntegrityError, match="append-only"), transaction.atomic():
            attempt()
