from apps.audit.models import AuditLog


def snapshot(instance):
    return {field: getattr(instance, field) for field in instance.AUDIT_FIELDS}


def record(actor, action, instance, before=None, after=None, extra=None):
    """Write one audit entry, or none if an update changed nothing."""
    before, after = before or {}, after or {}
    changes = {
        field: {"old": before.get(field), "new": after.get(field)}
        for field in instance.AUDIT_FIELDS
        if before.get(field) != after.get(field)
    }
    changes.update(extra or {})
    if action == AuditLog.Action.UPDATE and not changes:
        return None
    return AuditLog.objects.create(
        tenant_id=actor.tenant_id,
        actor=actor,
        action=action,
        entity_type=instance._meta.model_name,
        entity_id=instance.pk,
        changes=changes,
    )
