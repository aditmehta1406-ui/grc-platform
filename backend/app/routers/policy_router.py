from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from ..audit_logger import record_audit_event
from ..auth import require_permission
from ..database import get_db
from ..models import PolicyDocument, User
from ..schemas import PolicyCreate, PolicyUpdate

router = APIRouter(prefix="/api/policies", tags=["Policy & Procedure Repository"])


def serialize_policy(p: PolicyDocument) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "category": p.category,
        "version": p.version,
        "status": p.status,
        "owner_user_id": p.owner_user_id,
        "owner_name": p.owner.full_name if p.owner else None,
        "approver_user_id": p.approver_user_id,
        "approver_name": p.approver.full_name if p.approver else None,
        "effective_date": p.effective_date,
        "next_review_date": p.next_review_date,
        "summary": p.summary,
        "content": p.content,
        "linked_controls": p.linked_controls or [],
        "created_at": p.created_at,
        "updated_at": p.updated_at,
    }


@router.get("")
def list_policies(
    current_user: User = Depends(require_permission("policy:read")),
    db: Session = Depends(get_db),
):
    items = (
        db.query(PolicyDocument)
        .options(joinedload(PolicyDocument.owner), joinedload(PolicyDocument.approver))
        .filter(PolicyDocument.organization_id == current_user.organization_id)
        .order_by(PolicyDocument.updated_at.desc(), PolicyDocument.id.desc())
        .all()
    )
    return [serialize_policy(p) for p in items]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: PolicyCreate,
    current_user: User = Depends(require_permission("policy:write")),
    db: Session = Depends(get_db),
):
    doc = PolicyDocument(
        organization_id=current_user.organization_id,
        title=payload.title.strip(),
        category=payload.category.strip(),
        version=payload.version.strip() or "1.0",
        status=payload.status,
        owner_user_id=payload.owner_user_id or current_user.id,
        approver_user_id=payload.approver_user_id,
        effective_date=payload.effective_date,
        next_review_date=payload.next_review_date,
        summary=payload.summary.strip(),
        content=payload.content.strip(),
        linked_controls=payload.linked_controls,
    )
    db.add(doc)
    db.flush()
    record_audit_event(
        db,
        current_user,
        entity_type="policy",
        entity_id=doc.id,
        action="create_policy",
        old_value=None,
        new_value={"title": doc.title, "version": doc.version, "status": doc.status},
        details=f"Created policy {doc.title} v{doc.version}",
    )
    db.commit()
    refreshed = (
        db.query(PolicyDocument)
        .options(joinedload(PolicyDocument.owner), joinedload(PolicyDocument.approver))
        .filter(PolicyDocument.id == doc.id)
        .first()
    )
    return serialize_policy(refreshed)


@router.get("/{policy_id}")
def get_policy(
    policy_id: int,
    current_user: User = Depends(require_permission("policy:read")),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(PolicyDocument)
        .options(joinedload(PolicyDocument.owner), joinedload(PolicyDocument.approver))
        .filter(PolicyDocument.id == policy_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Policy not found.")
    if doc.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: policy belongs to another organisation.")
    return serialize_policy(doc)


@router.patch("/{policy_id}")
def update_policy(
    policy_id: int,
    payload: PolicyUpdate,
    current_user: User = Depends(require_permission("policy:write")),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(PolicyDocument)
        .options(joinedload(PolicyDocument.owner), joinedload(PolicyDocument.approver))
        .filter(PolicyDocument.id == policy_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Policy not found.")
    if doc.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    old_snap = {"status": doc.status, "version": doc.version}
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(doc, k, v)
    record_audit_event(
        db,
        current_user,
        entity_type="policy",
        entity_id=doc.id,
        action="update_policy",
        old_value=old_snap,
        new_value={"status": doc.status, "version": doc.version},
        details=f"Updated policy {doc.title}",
    )
    db.commit()
    db.refresh(doc)
    return serialize_policy(doc)
