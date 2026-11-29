from .models import AuditLog


def write_audit_log(*, actor, action, object_type, object_id='', metadata=None, ip=None):
    return AuditLog.objects.create(
        actor=actor if getattr(actor, 'is_authenticated', False) else None,
        action=action,
        object_type=object_type,
        object_id=str(object_id) if object_id is not None else '',
        metadata=metadata or {},
        ip=ip,
    )
