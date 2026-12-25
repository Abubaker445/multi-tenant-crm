"""Audit entries stay inside the actor's tenant and can never be changed or removed."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial"), ("accounts", "0001_initial")]
    operations = [
        migrations.RunSQL(
            """
            ALTER TABLE audit_auditlog ADD CONSTRAINT audit_auditlog_actor_id_same_tenant
                FOREIGN KEY (tenant_id, actor_id) REFERENCES accounts_user (tenant_id, id);

            CREATE FUNCTION audit_auditlog_append_only() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'audit entries are append-only' USING ERRCODE = '23001';
            END
            $$ LANGUAGE plpgsql;

            CREATE TRIGGER audit_auditlog_append_only BEFORE UPDATE OR DELETE ON audit_auditlog
                FOR EACH ROW EXECUTE FUNCTION audit_auditlog_append_only();
            """,
            """
            DROP TRIGGER audit_auditlog_append_only ON audit_auditlog;
            DROP FUNCTION audit_auditlog_append_only();
            ALTER TABLE audit_auditlog DROP CONSTRAINT audit_auditlog_actor_id_same_tenant;
            """,
        )
    ]
