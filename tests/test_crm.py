import pytest

from apps.crm.models import Customer, Lead

V1 = "/api/v1"


def test_customer_crud(a):
    created = a.as_employee.post(f"{V1}/customers/", {"name": "Zed", "email": "Zed@Example.test"})
    assert created.status_code == 201
    body = created.json()
    assert body["email"] == "zed@example.test"
    assert body["created_by"] == str(a.employee.pk)

    url = f"{V1}/customers/{body['id']}/"
    assert a.as_employee.get(url).json()["name"] == "Zed"
    assert a.as_employee.put(url, {"name": "Zed 2"}).json()["name"] == "Zed 2"
    assert a.as_admin.delete(url).status_code == 204
    assert a.as_admin.get(url).status_code == 404


def test_customer_email_is_unique_within_the_tenant(a):
    response = a.as_admin.post(f"{V1}/customers/", {"name": "x", "email": "SHARED@example.test"})
    assert response.status_code == 400
    assert "email" in response.json()["error"]["details"]
    for _ in range(2):  # Customers without an email never clash.
        assert a.as_admin.post(f"{V1}/customers/", {"name": "x"}).status_code == 201


def test_customer_with_leads_cannot_be_deleted(a):
    response = a.as_admin.delete(f"{V1}/customers/{a.customer.pk}/")
    assert response.status_code == 409
    assert Lead.objects.filter(pk=a.lead.pk, customer=a.customer).exists()


def test_lead_crud(a):
    created = a.as_employee.post(
        f"{V1}/leads/",
        {
            "title": "Deal",
            "customer": str(a.customer.pk),
            "assigned_to": str(a.employee.pk),
            "estimated_value": "150.50",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "new"
    assert body["customer_name"] == a.customer.name
    url = f"{V1}/leads/{body['id']}/"
    assert a.as_employee.patch(url, {"title": "Big deal"}).json()["title"] == "Big deal"
    assert a.as_employee.delete(url).status_code == 204


def test_lead_cannot_be_assigned_to_an_inactive_user(a):
    a.employee.is_active = False
    a.employee.save()
    body = {"title": "x", "assigned_to": str(a.employee.pk)}
    assert a.as_admin.patch(f"{V1}/leads/{a.lead.pk}/", body).status_code == 400
    assert a.as_admin.post(f"{V1}/leads/", body).status_code == 400


def test_lead_keeps_an_assignee_who_was_deactivated_later(a):
    a.lead.assigned_to = a.employee
    a.lead.save()
    a.employee.is_active = False
    a.employee.save()
    url = f"{V1}/leads/{a.lead.pk}/"

    response = a.as_admin.put(url, {"title": "Renamed", "assigned_to": str(a.employee.pk)})
    assert response.status_code == 200
    assert response.json()["title"] == "Renamed"

    # Once removed, the deactivated user cannot be assigned again.
    assert a.as_admin.patch(url, {"assigned_to": None}).status_code == 200
    assert a.as_admin.patch(url, {"assigned_to": str(a.employee.pk)}).status_code == 400


@pytest.mark.parametrize("start", Lead.Status.values)
@pytest.mark.parametrize("end", Lead.Status.values)
def test_lead_status_transitions(a, start, end):
    allowed = {
        ("new", "contacted"),
        ("new", "lost"),
        ("contacted", "qualified"),
        ("contacted", "lost"),
        ("qualified", "won"),
        ("qualified", "lost"),
        ("lost", "contacted"),
    }
    Lead.objects.filter(pk=a.lead.pk).update(status=start)
    response = a.as_employee.patch(f"{V1}/leads/{a.lead.pk}/", {"status": end})
    assert response.status_code == (200 if start == end or (start, end) in allowed else 400)


def test_new_lead_must_start_as_new(a):
    assert a.as_admin.post(f"{V1}/leads/", {"title": "x", "status": "won"}).status_code == 400


def test_pagination_is_complete_and_capped(a):
    Customer.objects.bulk_create(
        Customer(tenant=a.tenant, name="Same name", created_by=a.admin) for _ in range(119)
    )
    first = a.as_admin.get(f"{V1}/customers/").json()
    assert first["count"] == 120
    assert len(first["results"]) == 20

    seen = []
    for page in range(1, 7):
        url = f"{V1}/customers/?ordering=name&page={page}"
        seen += [row["id"] for row in a.as_admin.get(url).json()["results"]]
    assert len(seen) == len(set(seen)) == 120

    capped = a.as_admin.get(f"{V1}/customers/?page_size=5000").json()
    assert len(capped["results"]) == 100
    assert a.as_admin.get(f"{V1}/customers/?page=99").status_code == 404


def test_search_and_filters(a):
    def make(title, **fields):
        return Lead.objects.create(tenant=a.tenant, title=title, created_by=a.admin, **fields)

    make("Website redesign", status="won", estimated_value=500, source="Web")
    make("Mobile app", status="lost", estimated_value=50, assigned_to=a.employee)

    def titles(query):
        response = a.as_admin.get(f"{V1}/leads/?{query}")
        assert response.status_code == 200, response.content
        return {row["title"] for row in response.json()["results"]}

    assert titles("search=redesign") == {"Website redesign"}
    assert titles("search=alpha customer") == {"alpha lead"}  # Through the related customer.
    assert titles("status=won&status=lost") == {"Website redesign", "Mobile app"}
    assert titles("source=web") == {"Website redesign"}
    assert titles("min_value=100") == {"Website redesign"}
    assert titles(f"assigned_to={a.employee.pk}") == {"Mobile app"}
    assert titles(f"customer={a.customer.pk}") == {"alpha lead"}
    assert a.as_admin.get(f"{V1}/leads/?status=nonsense").status_code == 400
    assert a.as_admin.get(f"{V1}/leads/?customer=nonsense").status_code == 400


def test_errors_share_one_shape(a):
    responses = [
        a.as_admin.post(f"{V1}/customers/", {}),
        a.as_admin.post(f"{V1}/customers/", "{bad", content_type="application/json"),
        a.as_admin.get(f"{V1}/customers/not-a-uuid/"),
        a.as_admin.get(f"{V1}/nowhere/"),
        a.as_employee.get(f"{V1}/users/"),
        a.as_admin.delete(f"{V1}/users/{a.employee.pk}/"),
    ]
    assert [r.status_code for r in responses] == [400, 400, 404, 404, 403, 405]
    for response in responses:
        assert set(response.json()["error"]) == {"code", "message", "details"}


@pytest.mark.parametrize("value", ["-1", "abc", "99999999999999", "1.999"])
def test_bad_lead_values_are_rejected(a, value):
    response = a.as_admin.post(f"{V1}/leads/", {"title": "x", "estimated_value": value})
    assert response.status_code == 400
