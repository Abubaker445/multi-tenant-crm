# Multi-Tenant CRM API

A CRM backend for several independent companies on one application and one PostgreSQL schema. Built with Django REST Framework, with a React frontend that covers every endpoint.

- [Architecture and decisions](docs/ARCHITECTURE.md), also at `/#/architecture` in the app
- [ER diagram](docs/ER_DIAGRAM.md), also at `/#/er-diagram` in the app
- [OpenAPI file](docs/openapi.yaml), or Swagger UI at `/api/docs/` when running
- [Postman collection](postman/crm.postman_collection.json)

## Run with Docker

```bash
cp .env.example .env        # set SECRET_KEY, and DEBUG=True for the demo data
docker compose up --build
docker compose exec web python manage.py seed_demo
```

Then open http://localhost:8000/api/docs/.

## Run locally

Needs Python 3.11+ and PostgreSQL 14+.

```bash
createdb crm
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env        # set SECRET_KEY and DATABASE_URL, and DEBUG=True for the demo data
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Outside a demo, create the first Super Admin with `python manage.py create_super_admin you@example.com`.

## Frontend

Needs Node.js 22+ and the API running on port 8000, with Docker or locally.

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in with a demo account below. A company's users type its tenant slug as the company short name. For the Super Admin, choose **Super Admin** above the form.

| Page | Link | Who | API |
|---|---|---|---|
| Companies | `#/companies` | Super Admin | `/tenants/`, `activate`, `deactivate`, `first-admin` |
| Leads | `#/leads` | Tenant Admin, Employee | `/leads/` |
| Customers | `#/customers` | Tenant Admin, Employee | `/customers/` |
| Users | `#/users` | Tenant Admin | `/users/` |
| Audit log | `#/audit` | Tenant Admin | `/audit-logs/` |
| Your account | `#/account` | Everyone signed in | `/auth/me/`, `/auth/logout/` |
| Architecture | `#/architecture` | Anyone, no sign-in | |
| ER diagram | `#/er-diagram` | Anyone, no sign-in | |

Vite forwards `/api` to Django (set `API_URL` to change the address), so no CORS setup is needed. The diagrams are drawn from the Mermaid files in `docs/diagrams/`.

Role checks in the UI only hide what a user cannot do. The API enforces every rule.

## Demo accounts

`seed_demo` only runs with `DEBUG=True`. Every password is `Demo-pass-2468`.

| Tenant slug | Email | Role |
|---|---|---|
| (none) | root@platform.test | Super Admin |
| acme | admin@acme.test | Tenant Admin |
| acme | employee@acme.test | Employee |
| globex | admin@globex.test | Tenant Admin |
| globex | employee@globex.test | Employee |

```bash
curl -X POST localhost:8000/api/v1/auth/login/ -H 'Content-Type: application/json' \
  -d '{"tenant": "acme", "email": "admin@acme.test", "password": "Demo-pass-2468"}'
```

Send the `access` token as `Authorization: Bearer <token>`.

## Endpoints

All paths start with `/api/v1`.

| Path | Methods | Who |
|---|---|---|
| `/auth/login/`, `/auth/refresh/` | POST | Anyone |
| `/auth/logout/`, `/auth/me/` | POST, GET | Any signed-in user |
| `/tenants/`, `/tenants/{id}/` | GET, POST, PUT, PATCH | Super Admin |
| `/tenants/{id}/activate/`, `/deactivate/`, `/first-admin/` | POST | Super Admin |
| `/users/`, `/users/{id}/` | GET, POST, PUT, PATCH | Tenant Admin |
| `/customers/`, `/customers/{id}/` | GET, POST, PUT, PATCH | Tenant Admin, Employee |
| `/customers/{id}/` | DELETE | Tenant Admin |
| `/leads/`, `/leads/{id}/` | GET, POST, PUT, PATCH, DELETE | Tenant Admin, Employee |
| `/audit-logs/`, `/audit-logs/{id}/` | GET | Tenant Admin |

Lists accept `page`, `page_size` (up to 100), `search` and `ordering`, plus filters such as `/leads/?status=new&status=contacted&min_value=500`. Swagger lists them all.

Lead status moves `new → contacted → qualified → won`. Any open lead can become `lost`, and a lost lead can return to `contacted`.

### Errors

```json
{"error": {"code": "validation_error", "message": "The request is invalid.", "details": {"name": ["This field is required."]}}}
```

| Status | Meaning |
|---|---|
| 400 | Invalid data, or a payload that tries to set the tenant |
| 401 | Missing, invalid or expired token; wrong credentials |
| 403 | Role not allowed, or tenant deactivated |
| 404 | Not found, or belongs to another tenant |
| 409 | Conflict, such as deleting a customer that has leads |
| 429 | Too many login attempts |

## Tests

```bash
pytest
```

The tests need PostgreSQL, because the composite foreign keys and triggers are part of what is tested. The database user must be allowed to create databases.

| Mandatory scenario | Test |
|---|---|
| Tenant A cannot read, update or delete tenant B's records | `test_tenant_isolation.py::test_foreign_record_id_behaves_like_a_missing_one` |
| Ownership cannot be changed through payloads | `test_tenant_isolation.py::test_payload_cannot_choose_the_tenant` |
| Employees cannot perform administrator operations | `test_permissions.py::test_role_matrix` |
| Deactivated tenants are locked out | `test_auth.py::test_deactivated_tenant_is_locked_out_everywhere` |
| Invalid or expired JWTs are rejected | `test_auth.py::test_invalid_tokens_are_rejected` |
| Foreign keys cannot cross tenants | `test_tenant_isolation.py::test_lead_cannot_reference_foreign_records`, `::test_database_refuses_cross_tenant_references` |

## Demonstration

Import the Postman collection and run it from top to bottom against freshly seeded data. It signs in as each role, works with customers and leads, attempts cross-tenant access, reads the audit log and deactivates a tenant. Each request checks its own result.

## Layout

```
config/          settings and URLs
apps/common/     tenant scoping, audited writes, permissions, error format
apps/tenants/    tenants
apps/accounts/   users, login, JWT authentication
apps/crm/        customers and leads
apps/audit/      audit log
tests/
frontend/        React app (Vite)
```
