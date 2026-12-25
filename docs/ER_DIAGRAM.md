# ER diagram

```mermaid
erDiagram
    TENANT |o--o{ USER : "employs"
    TENANT ||--o{ CUSTOMER : "owns"
    TENANT ||--o{ LEAD : "owns"
    TENANT |o--o{ AUDIT_LOG : "scopes"
    CUSTOMER |o--o{ LEAD : "has"
    USER |o--o{ LEAD : "is assigned"
    USER ||--o{ LEAD : "created"
    USER ||--o{ CUSTOMER : "created"
    USER ||--o{ AUDIT_LOG : "acted"

    TENANT {
        uuid id PK
        string name
        string slug UK
        bool is_active
    }
    USER {
        uuid id PK
        uuid tenant_id FK "null only for super_admin"
        string email "unique per tenant"
        string full_name
        string role "super_admin, tenant_admin, employee"
        string password "hash"
        bool is_active
    }
    CUSTOMER {
        uuid id PK
        uuid tenant_id FK
        string name
        string email "unique per tenant if set"
        string phone
        string company
        string notes
        uuid created_by_id FK "same tenant"
    }
    LEAD {
        uuid id PK
        uuid tenant_id FK
        string title
        uuid customer_id FK "same tenant, optional"
        uuid assigned_to_id FK "same tenant, optional"
        string contact_name
        string contact_email
        string contact_phone
        string source
        string status "new, contacted, qualified, won, lost"
        decimal estimated_value
        string notes
        uuid created_by_id FK "same tenant"
    }
    AUDIT_LOG {
        bigint id PK
        uuid tenant_id FK "null for platform actions"
        uuid actor_id FK "same tenant"
        string action "create, update, delete"
        string entity_type
        uuid entity_id
        json changes
        datetime created_at
    }
```

`created_at` and `updated_at` exist on every table except the audit log, which only has `created_at`.

## Rules the database enforces

- **Same tenant only.** A lead's customer, assignee and author, a customer's author and an audit entry's actor are composite foreign keys that include `tenant_id`.
- **Unique within a tenant.** User emails, and customer emails when set.
- **Role and tenant agree.** Only a Super Admin has no tenant.
- **Valid leads.** The status must be a known one and the value cannot be negative.
- **Permanent audit entries.** A trigger refuses UPDATE and DELETE.
