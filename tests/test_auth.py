"""Mandatory: bad tokens and deactivated tenants are locked out."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import jwt
import pytest
from django.conf import settings
from django.db import connection
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from tests.conftest import PASSWORD, client_for

V1 = "/api/v1"
PROTECTED = ["auth/me", "tenants", "users", "customers", "leads", "audit-logs"]


def login(tenant, email, password=PASSWORD):
    body = {"email": email, "password": password}
    if tenant:
        body["tenant"] = tenant
    return APIClient().post(f"{V1}/auth/login/", body)


def with_token(token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


def test_login_and_me(a, root):
    tokens = login("Alpha", "ADMIN@alpha.test").json()
    me = with_token(tokens["access"]).get(f"{V1}/auth/me/").json()
    assert (me["email"], me["role"], me["tenant"]) == ("admin@alpha.test", "tenant_admin", "alpha")
    assert login(None, "root@platform.test").status_code == 200


def test_failed_logins_look_the_same(a, b, root):
    attempts = [
        login("alpha", a.admin.email, "wrong"),
        login("alpha", "nobody@alpha.test"),
        login("no-such-tenant", a.admin.email),
        login("beta", a.admin.email),  # Right password, wrong tenant.
        login(None, a.admin.email),  # A tenant user cannot use the Super Admin login.
        login("alpha", root.user.email),
    ]
    assert {r.status_code for r in attempts} == {401}
    assert len({r.content for r in attempts}) == 1


def test_login_is_rate_limited(a):
    codes = [login("alpha", a.admin.email, "wrong").status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    spoofed = APIClient().post(
        f"{V1}/auth/login/",
        {"tenant": "alpha", "email": a.admin.email, "password": PASSWORD},
        HTTP_X_FORWARDED_FOR="203.0.113.9",
    )
    assert spoofed.status_code == 429


@pytest.mark.parametrize("path", PROTECTED)
def test_missing_token_is_rejected(path):
    assert APIClient().get(f"{V1}/{path}/").status_code == 401


def test_invalid_tokens_are_rejected(a):
    expired = AccessToken.for_user(a.admin)
    expired.set_exp(lifetime=-timedelta(seconds=1))
    good = str(AccessToken.for_user(a.admin))
    claims = jwt.decode(good, options={"verify_signature": False})
    header, _, signature = good.split(".")
    other_payload = str(AccessToken.for_user(a.employee)).split(".")[1]

    tokens = {
        "expired": str(expired),
        "garbage": "not-a-token",
        "payload swapped": f"{header}.{other_payload}.{signature}",
        "wrong key": jwt.encode(claims, "x" * 40, algorithm="HS256"),
        "unsigned": jwt.encode(claims, None, algorithm="none"),
        "refresh used as access": str(RefreshToken.for_user(a.admin)),
    }
    for name, token in tokens.items():
        response = with_token(token).get(f"{V1}/customers/")
        assert response.status_code == 401, name
    assert with_token(good).get(f"{V1}/customers/").status_code == 200


def test_role_and_tenant_claims_in_a_token_are_not_trusted(a, b):
    claims = jwt.decode(str(AccessToken.for_user(a.employee)), options={"verify_signature": False})
    claims |= {"role": "tenant_admin", "tenant_id": str(b.tenant.pk)}
    client = with_token(jwt.encode(claims, settings.SIMPLE_JWT["SIGNING_KEY"], algorithm="HS256"))
    rows = client.get(f"{V1}/customers/").json()["results"]
    assert [row["id"] for row in rows] == [str(a.customer.pk)]
    assert client.get(f"{V1}/users/").status_code == 403


def test_deactivated_tenant_is_locked_out_everywhere(a, b, root):
    refresh = str(RefreshToken.for_user(a.admin))
    assert root.client.post(f"{V1}/tenants/{a.tenant.pk}/deactivate/").status_code == 200

    for path in PROTECTED:
        response = a.as_admin.get(f"{V1}/{path}/")  # Token issued before deactivation.
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "tenant_inactive"
    assert a.as_employee.post(f"{V1}/customers/", {"name": "x"}).status_code == 403
    assert login("alpha", a.admin.email).status_code == 403
    assert login("alpha", a.admin.email, "wrong").status_code == 401
    assert APIClient().post(f"{V1}/auth/refresh/", {"refresh": refresh}).status_code == 403
    assert b.as_admin.get(f"{V1}/customers/").status_code == 200  # Others are unaffected.

    root.client.post(f"{V1}/tenants/{a.tenant.pk}/activate/")
    assert a.as_admin.get(f"{V1}/customers/").status_code == 200


def test_deactivated_user_loses_access_at_once(a):
    a.as_admin.patch(f"{V1}/users/{a.employee.pk}/", {"is_active": False})
    assert a.as_employee.get(f"{V1}/customers/").status_code == 401
    assert login("alpha", a.employee.email).status_code == 401


def test_password_change_revokes_old_tokens(a):
    refresh = str(RefreshToken.for_user(a.employee))
    a.as_admin.patch(f"{V1}/users/{a.employee.pk}/", {"password": "Another-pass-77"})
    assert a.as_employee.get(f"{V1}/customers/").status_code == 401
    assert APIClient().post(f"{V1}/auth/refresh/", {"refresh": refresh}).status_code == 401
    assert login("alpha", a.employee.email, "Another-pass-77").status_code == 200


def test_refresh_rotates_and_logout_revokes(a):
    first = login("alpha", a.admin.email).json()["refresh"]
    pair = APIClient().post(f"{V1}/auth/refresh/", {"refresh": first}).json()
    assert APIClient().post(f"{V1}/auth/refresh/", {"refresh": first}).status_code == 401

    logout = {"refresh": pair["refresh"]}
    assert client_for(a.employee).post(f"{V1}/auth/logout/", logout).status_code == 400
    assert with_token(pair["access"]).post(f"{V1}/auth/logout/", logout).status_code == 204
    assert APIClient().post(f"{V1}/auth/refresh/", logout).status_code == 401


@pytest.mark.django_db(transaction=True)
def test_refresh_token_sent_many_times_at_once_works_once(a):
    body = {"refresh": str(RefreshToken.for_user(a.admin))}

    def refresh(_):
        try:
            return APIClient().post(f"{V1}/auth/refresh/", body).status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(8) as pool:
        codes = sorted(pool.map(refresh, range(8)))
    assert codes == [200] + [401] * 7
