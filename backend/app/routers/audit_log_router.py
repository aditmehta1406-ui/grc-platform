from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..auth import require_permission
from ..database import get_db
from ..models import AuditLog, User

router = APIRouter(prefix="/api/audit-logs", tags=["Traceability Audit Log"])


@router.get("")
def list_audit_logs(
    entity_type: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    current_user: User = Depends(require_permission("audit_logs:read")),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog).filter(AuditLog.organization_id == current_user.organization_id)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    logs = query.order_by(AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": log.id,
            "actor_name": log.actor_name,
            "actor_email": log.actor_email,
            "actor_role": log.actor_role,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "action": log.action,
            "old_value": log.old_value,
            "new_value": log.new_value,
            "details": log.details,
            "created_at": log.created_at,
        }
        for log in logs
    ]
