"""Composite foreign keys: a reference must stay inside its own tenant.

Django cannot declare multi-column foreign keys, hence the SQL. If the reference is NULL
the constraint does not apply (MATCH SIMPLE), which is what optional references need.
"""

from django.db import migrations

KEYS = [
    ("crm_customer", "created_by_id", "accounts_user"),
    ("crm_lead", "created_by_id", "accounts_user"),
    ("crm_lead", "assigned_to_id", "accounts_user"),
    ("crm_lead", "customer_id", "crm_customer"),
]


def add_key(table, column, target):
    name = f"{table}_{column}_same_tenant"
    return migrations.RunSQL(
        f"ALTER TABLE {table} ADD CONSTRAINT {name} "
        f"FOREIGN KEY (tenant_id, {column}) REFERENCES {target} (tenant_id, id)",
        f"ALTER TABLE {table} DROP CONSTRAINT {name}",
    )


class Migration(migrations.Migration):
    dependencies = [("crm", "0001_initial"), ("accounts", "0001_initial")]
    operations = [add_key(*key) for key in KEYS]
