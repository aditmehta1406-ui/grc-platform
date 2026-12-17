from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from ..audit_logger import record_audit_event
from ..auth import has_permission, require_permission
from ..database import get_db
from ..models import CorrectiveAction, InternalAudit, Nonconformity, User
from ..schemas import (
    CorrectiveActionCreate,
    CorrectiveActionUpdate,
    InternalAuditCreate,
    InternalAuditUpdate,
    NonconformityCreate,
    NonconformityUpdate,
)

router = APIRouter(prefix="/api/audits", tags=["Internal Audits & CAPA"])


def _is_overdue(due_date: date | None, status_val: str, closed_statuses: set[str]) -> bool:
    return bool(due_date and due_date < date.today() and status_val not in closed_statuses)


def serialize_ca(ca: CorrectiveAction) -> dict:
    return {
        "id": ca.id,
        "nonconformity_id": ca.nonconformity_id,
        "title": ca.title,
        "action_plan": ca.action_plan,
        "root_cause_notes": ca.root_cause_notes,
        "owner_user_id": ca.owner_user_id,
        "owner_name": ca.owner.full_name if ca.owner else None,
        "due_date": ca.due_date,
        "is_overdue": _is_overdue(ca.due_date, ca.status, {"verified_closed"}),
        "status": ca.status,
        "effectiveness_check_notes": ca.effectiveness_check_notes,
        "effectiveness_verified": ca.effectiveness_verified,
        "verified_by_name": ca.verified_by.full_name if ca.verified_by else None,
        "verified_at": ca.verified_at,
        "created_at": ca.created_at,
    }


def serialize_nc(nc: Nonconformity) -> dict:
    return {
        "id": nc.id,
        "audit_id": nc.audit_id,
        "nc_code": nc.nc_code,
        "title": nc.title,
        "severity": nc.severity,
        "clause_or_control_code": nc.clause_or_control_code,
        "description": nc.description,
        "root_cause": nc.root_cause,
        "containment_notes": nc.containment_notes,
        "owner_user_id": nc.owner_user_id,
        "owner_name": nc.owner.full_name if nc.owner else None,
        "due_date": nc.due_date,
        "is_overdue": _is_overdue(nc.due_date, nc.status, {"closed"}),
        "status": nc.status,
        "closed_at": nc.closed_at,
        "closed_by_name": nc.closed_by.full_name if nc.closed_by else None,
        "corrective_actions": [serialize_ca(ca) for ca in nc.corrective_actions],
        "created_at": nc.created_at,
    }


def serialize_audit(a: InternalAudit) -> dict:
    return {
        "id": a.id,
        "audit_code": a.audit_code,
        "title": a.title,
        "scope": a.scope,
        "criteria": a.criteria,
        "lead_auditor_id": a.lead_auditor_id,
        "lead_auditor_name": a.lead_auditor.full_name if a.lead_auditor else None,
        "scheduled_date": a.scheduled_date,
        "status": a.status,
        "checklist_items": a.checklist_items or [],
        "findings_summary": a.findings_summary,
        "nonconformity_count": len(a.nonconformities),
        "created_at": a.created_at,
        "updated_at": a.updated_at,
    }


@router.get("")
def list_audits(
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    audits = (
        db.query(InternalAudit)
        .options(joinedload(InternalAudit.lead_auditor), joinedload(InternalAudit.nonconformities))
        .filter(InternalAudit.organization_id == current_user.organization_id)
        .order_by(InternalAudit.id.desc())
        .all()
    )
    return [serialize_audit(a) for a in audits]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_audit(
    payload: InternalAuditCreate,
    current_user: User = Depends(require_permission("audit:write")),
    db: Session = Depends(get_db),
):
    cnt = db.query(InternalAudit).filter(InternalAudit.organization_id == current_user.organization_id).count()
    audit = InternalAudit(
        organization_id=current_user.organization_id,
        audit_code=f"AUD-2026-{cnt + 1:02d}",
        title=payload.title.strip(),
        scope=payload.scope.strip(),
        criteria=payload.criteria.strip(),
        lead_auditor_id=payload.lead_auditor_id or current_user.id,
        scheduled_date=payload.scheduled_date or date.today(),
        status=payload.status,
        checklist_items=[c.model_dump() for c in payload.checklist_items],
        findings_summary=payload.findings_summary.strip(),
    )
    db.add(audit)
    db.commit()
    refreshed = (
        db.query(InternalAudit)
        .options(joinedload(InternalAudit.lead_auditor), joinedload(InternalAudit.nonconformities))
        .filter(InternalAudit.id == audit.id)
        .first()
    )
    return serialize_audit(refreshed)


@router.patch("/{audit_id}")
def update_audit(
    audit_id: int,
    payload: InternalAuditUpdate,
    current_user: User = Depends(require_permission("audit:write")),
    db: Session = Depends(get_db),
):
    audit = (
        db.query(InternalAudit)
        .options(joinedload(InternalAudit.lead_auditor), joinedload(InternalAudit.nonconformities))
        .filter(InternalAudit.id == audit_id)
        .first()
    )
    if not audit:
        raise HTTPException(status_code=404, detail="Internal audit not found.")
    if audit.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    updates = payload.model_dump(exclude_unset=True)
    if "checklist_items" in updates and updates["checklist_items"] is not None:
        updates["checklist_items"] = [c.model_dump() if hasattr(c, "model_dump") else c for c in updates["checklist_items"]]
    for k, v in updates.items():
        setattr(audit, k, v)
    db.commit()
    db.refresh(audit)
    return serialize_audit(audit)


@router.get("/nonconformities")
def list_nonconformities(
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Nonconformity)
        .options(
            joinedload(Nonconformity.owner),
            joinedload(Nonconformity.closed_by),
            joinedload(Nonconformity.corrective_actions).joinedload(CorrectiveAction.owner),
            joinedload(Nonconformity.corrective_actions).joinedload(CorrectiveAction.verified_by),
        )
        .filter(Nonconformity.organization_id == current_user.organization_id)
        .order_by(Nonconformity.id.desc())
        .all()
    )
    return [serialize_nc(nc) for nc in items]


@router.post("/nonconformities", status_code=status.HTTP_201_CREATED)
def create_nonconformity(
    payload: NonconformityCreate,
    current_user: User = Depends(require_permission("audit:write")),
    db: Session = Depends(get_db),
):
    if payload.audit_id:
        audit = db.query(InternalAudit).filter(InternalAudit.id == payload.audit_id).first()
        if not audit or audit.organization_id != current_user.organization_id:
            raise HTTPException(status_code=403, detail="Referenced audit not found in your organisation.")

    cnt = db.query(Nonconformity).filter(Nonconformity.organization_id == current_user.organization_id).count()
    nc = Nonconformity(
        organization_id=current_user.organization_id,
        audit_id=payload.audit_id,
        nc_code=f"NC-{cnt + 1:03d}",
        title=payload.title.strip(),
        severity=payload.severity,
        clause_or_control_code=payload.clause_or_control_code.strip(),
        description=payload.description.strip(),
        root_cause=payload.root_cause.strip(),
        containment_notes=payload.containment_notes.strip(),
        owner_user_id=payload.owner_user_id,
        due_date=payload.due_date,
        status="open",
        created_by_id=current_user.id,
    )
    db.add(nc)
    db.commit()
    refreshed = (
        db.query(Nonconformity)
        .options(
            joinedload(Nonconformity.owner),
            joinedload(Nonconformity.closed_by),
            joinedload(Nonconformity.corrective_actions).joinedload(CorrectiveAction.owner),
            joinedload(Nonconformity.corrective_actions).joinedload(CorrectiveAction.verified_by),
        )
        .filter(Nonconformity.id == nc.id)
        .first()
    )
    return serialize_nc(refreshed)


@router.patch("/nonconformities/{nc_id}")
def update_nonconformity(
    nc_id: int,
    payload: NonconformityUpdate,
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    if not (
        has_permission(current_user, "audit:write")
        or has_permission(current_user, "checklist:write")
    ):
        raise HTTPException(status_code=403, detail="Your role cannot update nonconformities.")

    nc = (
        db.query(Nonconformity)
        .options(
            joinedload(Nonconformity.owner),
            joinedload(Nonconformity.closed_by),
            joinedload(Nonconformity.corrective_actions).joinedload(CorrectiveAction.owner),
            joinedload(Nonconformity.corrective_actions).joinedload(CorrectiveAction.verified_by),
        )
        .filter(Nonconformity.id == nc_id)
        .first()
    )
    if not nc:
        raise HTTPException(status_code=404, detail="Nonconformity not found.")
    if nc.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    updates = payload.model_dump(exclude_unset=True)
    target_status = updates.get("status", nc.status)
    target_root_cause = updates.get("root_cause", nc.root_cause or "")

    # G-09 strict closure gate: cannot close without root cause AND verified corrective action
    if target_status == "closed":
        if not has_permission(current_user, "audit:verify"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an Auditor or Administrator can verify and close a nonconformity.",
            )
        if not target_root_cause.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot close nonconformity: root-cause analysis is required before closure.",
            )
        if not nc.corrective_actions:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot close nonconformity: at least one corrective action with effectiveness verification is required.",
            )
        unverified = [ca for ca in nc.corrective_actions if not ca.effectiveness_verified or ca.status != "verified_closed"]
        if unverified:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot close nonconformity: all corrective actions must pass effectiveness verification first.",
            )
        nc.closed_at = datetime.now(timezone.utc)
        nc.closed_by_id = current_user.id

    old_status = nc.status
    for k, v in updates.items():
        setattr(nc, k, v)
    record_audit_event(
        db,
        current_user,
        entity_type="nonconformity",
        entity_id=nc.nc_code,
        action="update_nonconformity",
        old_value={"status": old_status},
        new_value={"status": nc.status, "root_cause": nc.root_cause},
        details=f"Updated {nc.nc_code}",
    )
    db.commit()
    db.refresh(nc)
    return serialize_nc(nc)


@router.post("/nonconformities/{nc_id}/actions", status_code=status.HTTP_201_CREATED)
def create_corrective_action(
    nc_id: int,
    payload: CorrectiveActionCreate,
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    if not (
        has_permission(current_user, "audit:write")
        or has_permission(current_user, "checklist:write")
    ):
        raise HTTPException(status_code=403, detail="Your role cannot create corrective actions.")

    nc = db.query(Nonconformity).filter(Nonconformity.id == nc_id).first()
    if not nc:
        raise HTTPException(status_code=404, detail="Nonconformity not found.")
    if nc.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    ca = CorrectiveAction(
        organization_id=current_user.organization_id,
        nonconformity_id=nc.id,
        title=payload.title.strip(),
        action_plan=payload.action_plan.strip(),
        root_cause_notes=payload.root_cause_notes.strip(),
        owner_user_id=payload.owner_user_id or nc.owner_user_id or current_user.id,
        due_date=payload.due_date,
        status="open",
    )
    if not (nc.root_cause or "").strip():
        nc.root_cause = payload.root_cause_notes.strip()
    if nc.status == "open":
        nc.status = "in_progress"

    db.add(ca)
    db.commit()
    refreshed = (
        db.query(CorrectiveAction)
        .options(joinedload(CorrectiveAction.owner), joinedload(CorrectiveAction.verified_by))
        .filter(CorrectiveAction.id == ca.id)
        .first()
    )
    return serialize_ca(refreshed)


@router.patch("/actions/{action_id}")
def update_corrective_action(
    action_id: int,
    payload: CorrectiveActionUpdate,
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    if not (
        has_permission(current_user, "audit:write")
        or has_permission(current_user, "checklist:write")
    ):
        raise HTTPException(status_code=403, detail="Your role cannot update corrective actions.")

    ca = (
        db.query(CorrectiveAction)
        .options(joinedload(CorrectiveAction.owner), joinedload(CorrectiveAction.verified_by))
        .filter(CorrectiveAction.id == action_id)
        .first()
    )
    if not ca:
        raise HTTPException(status_code=404, detail="Corrective action not found.")
    if ca.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    updates = payload.model_dump(exclude_unset=True)
    target_status = updates.get("status", ca.status)
    target_rc = updates.get("root_cause_notes", ca.root_cause_notes or "")
    target_eff_notes = updates.get("effectiveness_check_notes", ca.effectiveness_check_notes or "")
    target_eff_verified = updates.get("effectiveness_verified", ca.effectiveness_verified)

    if target_status == "verified_closed" or updates.get("effectiveness_verified") is True:
        if not has_permission(current_user, "audit:verify"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an Auditor or Administrator can verify effectiveness and close a corrective action.",
            )
        if not target_rc.strip():
            raise HTTPException(status_code=422, detail="Root-cause notes are required before verification.")
        if not target_eff_notes.strip() or not target_eff_verified:
            raise HTTPException(
                status_code=422,
                detail="Effectiveness check notes and verification confirmation are required before closing.",
            )
        ca.verified_by_id = current_user.id
        ca.verified_at = datetime.now(timezone.utc)
        updates["status"] = "verified_closed"
        updates["effectiveness_verified"] = True

    old_ca_status = ca.status
    for k, v in updates.items():
        setattr(ca, k, v)
    record_audit_event(
        db,
        current_user,
        entity_type="corrective_action",
        entity_id=ca.id,
        action="update_corrective_action",
        old_value={"status": old_ca_status},
        new_value={"status": ca.status, "effectiveness_verified": ca.effectiveness_verified},
        details=f"Updated corrective action: {ca.title}",
    )
    db.commit()
    db.refresh(ca)
    return serialize_ca(ca)
