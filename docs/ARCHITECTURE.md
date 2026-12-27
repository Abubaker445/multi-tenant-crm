# Architecture

The database design is in [ER_DIAGRAM.md](ER_DIAGRAM.md). With the app running, both are also at `#/architecture` and `#/er-diagram`.

## The whole app

```mermaid
flowchart LR
    subgraph browser["Browser"]
        direction TB
        UI["React app<br/>companies, users, customers,<br/>leads, audit log"]
        Client["api.js<br/>adds the token and<br/>refreshes it when it expires"]
        UI --> Client
    end
    subgraph django["Django REST Framework"]
        direction TB
        Auth["Authentication<br/>JWT gives the user; role and<br/>tenant come from the database"]
        Role["Role check<br/>Super Admin, Tenant Admin, Employee"]
        Scope["Tenant filter<br/>only rows of the user's own tenant"]
        Serial["Validation<br/>refuses a tenant in the data,<br/>checks references"]
        Audit["Save<br/>the change and its audit entry together"]
        Auth --> Role --> Scope --> Serial --> Audit
    end
    subgraph pg["PostgreSQL, one shared schema"]
        direction TB
        Tables[("tenant, user, customer,<br/>lead, audit log")]
        Keys["Composite foreign keys<br/>block links between tenants"]
        Trigger["Trigger<br/>keeps the audit log append-only"]
        Tables --- Keys --- Trigger
    end
    browser -->|"JSON with<br/>Bearer token"| django
    django -->|"one transaction<br/>per request"| pg
```

## One request

```mermaid
sequenceDiagram
    participant U as React app
    participant A as Django API
    participant D as PostgreSQL
    U->>A: PATCH /customers/{id}/ with access token
    A->>A: Check signature and expiry
    A->>D: Load user with role and tenant
    alt Token invalid, or user deactivated
        A-->>U: 401
    else Tenant deactivated, or role not allowed
        A-->>U: 403
    end
    A->>D: Lock the row where id and tenant_id match
    alt Missing, or belongs to another tenant
        A-->>U: 404
    end
    A->>A: Validate, refuse any tenant in the data
    A->>D: Save the change
    A->>D: Add the audit entry
    D-->>A: Commit both, or neither
    A-->>U: 200 with the updated customer
```

## How tenant isolation works

Isolation does not rest on one check. A request passes four layers:

1. **Authentication.** The JWT only identifies the user. `TenantJWTAuthentication` loads the user, role and tenant from the database on every request. Role or tenant claims in a token are never read, and deactivating a tenant takes effect on its next request.
2. **Querysets.** `TenantQuerysetMixin` is the only place where tenant-owned rows are selected, and it filters by the user's tenant. A record of another tenant is simply not found: the answer is the same 404 as for an ID that does not exist. A test fails if a new endpoint is registered without this mixin.
3. **Serializers.** A payload containing `tenant` or `tenant_id` gets a 400. `TenantRelatedField` resolves references inside the caller's tenant only.
4. **PostgreSQL.** Every reference between tenant-owned tables has a composite foreign key, for example `(tenant_id, customer_id) → customer (tenant_id, id)`. The database refuses a cross-tenant reference even if application code is wrong.

Existence is treated as information too. Foreign IDs in filters, references and URLs are answered exactly like unknown IDs, and an email address used by another tenant is not reported as taken.

## Decisions

| Decision | Reason |
|---|---|
| Login takes a tenant slug, email and password | Emails are unique per tenant. A globally unique email would tell a Tenant Admin that an address is registered with another company. The slug only selects where to look for the credentials; it grants nothing. |
| Super Admin has no access to tenant data | Super Admins only manage tenants and bootstrap each tenant's first admin, not tenant data. |
| Tenants and users are deactivated, not deleted | History and audit entries keep pointing at real rows. |
| A tenant keeps at least one active administrator | Otherwise it would lock itself out, as the Super Admin cannot manage its users. |
| A customer with leads cannot be deleted (409) | Deleting leads silently would lose sales history. |
| Audit entry and change share one transaction | Neither can exist without the other. A trigger makes the table append-only. |
| Platform actions are stored with no tenant | The Super Admin's activity is recorded but not shown in a tenant's audit log. |
| Rows are locked during writes | Status transitions and audit "old" values are checked against the current row, not a stale copy. |
| UUID primary keys | IDs cannot be guessed or counted. This is a convenience, not the protection. |

## Indexes

Indexes on tenant-owned tables start with `tenant_id`, matching the filter that every query has. They cover the default sort order, lead status, customer and assignee, and the audit history of one record.

## Known limits

- Text search uses `ILIKE '%term%'`, which scans the tenant's rows. For large tenants, add a `pg_trgm` index.
- The login limit counts in process memory, so each worker counts separately. Use a shared cache (such as Redis) when running multiple workers.
- Row-level security in PostgreSQL would add a layer for reads. It was left out because it needs a separate database role and per-request session state.
- Signing out revokes the refresh token. An access token already issued keeps working until it expires (15 minutes by default, `JWT_ACCESS_MINUTES`). Deactivating the user or tenant, or changing the password, blocks it at once.
- Platform audit entries are recorded in the database but do not yet have an API endpoint.
