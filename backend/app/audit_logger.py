from sqlalchemy.orm import Session
from .models import AuditLog, User


def record_audit_event(
    db: Session,
    user: User,
    entity_type: str,
    entity_id: str | int,
    action: str,
    old_value: dict | str | None = None,
    new_value: dict | str | None = None,
    details: str = "",
):
    entry = AuditLog(
        organization_id=user.organization_id,
        actor_user_id=user.id,
        actor_name=user.full_name,
        actor_email=user.email,
        actor_role=user.role,
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        old_value=old_value,
        new_value=new_value,
        details=details,
    )
    db.add(entry)
