from apps.accounts.models import AuditLog


def log_audit(actor, action: str, entity_type: str, entity_id, description: str, before=None, after=None, ip_address=None):
    """Write an append-only audit entry (never store passwords, tokens, or AI payloads)."""
    AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        description=description,
        before_json=before,
        after_json=after,
        ip_address=ip_address,
    )
