from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from ..audit_logger import record_audit_event
from ..auth import require_permission
from ..database import get_db
from ..iso27001_data import EDITION
from ..models import AssessmentItem, EvidenceMapping, StandardItem, User
from ..schemas import SoAEntryUpdate

router = APIRouter(prefix="/api/soa", tags=["Statement of Applicability (SoA)"])


@router.get("")
def get_soa(
    current_user: User = Depends(require_permission("soa:read")),
    db: Session = Depends(get_db),
):
    controls = (
        db.query(AssessmentItem)
        .join(StandardItem, AssessmentItem.standard_item_id == StandardItem.id)
        .options(
            joinedload(AssessmentItem.standard_item),
            joinedload(AssessmentItem.owner),
        )
        .filter(
            AssessmentItem.organization_id == current_user.organization_id,
            StandardItem.item_type == "control",
        )
        .order_by(StandardItem.sort_order.asc())
        .all()
    )

    ev_counts_rows = (
        db.query(EvidenceMapping.assessment_item_id)
        .join(AssessmentItem, EvidenceMapping.assessment_item_id == AssessmentItem.id)
        .filter(AssessmentItem.organization_id == current_user.organization_id)
        .all()
    )
    ev_counts = {}
    for (aid,) in ev_counts_rows:
        ev_counts[aid] = ev_counts.get(aid, 0) + 1

    rows = []
    included_count = 0
    excluded_count = 0
    implemented_count = 0
    for rec in controls:
        std = rec.standard_item
        is_excluded = rec.applicability == "excluded" or rec.status == "not_applicable"
        if is_excluded:
            excluded_count += 1
        else:
            included_count += 1
            if rec.status == "compliant":
                implemented_count += 1
        rows.append({
            "assessment_id": rec.id,
            "code": std.code,
            "theme": std.theme,
            "title": std.title,
            "objective": std.objective,
            "applicability": "excluded" if is_excluded else "applicable",
            "status": rec.status,
            "rationale": rec.rationale or "",
            "implementation_notes": rec.implementation_notes or "",
            "owner_name": rec.owner.full_name if rec.owner else None,
            "evidence_count": ev_counts.get(rec.id, 0),
            "updated_at": rec.updated_at,
        })

    return {
        "edition": EDITION,
        "summary": {
            "total_controls": len(rows),
            "included": included_count,
            "excluded": excluded_count,
            "implemented": implemented_count,
        },
        "items": rows,
    }


@router.patch("/{assessment_id}")
def update_soa_entry(
    assessment_id: int,
    payload: SoAEntryUpdate,
    current_user: User = Depends(require_permission("soa:write")),
    db: Session = Depends(get_db),
):
    rec = (
        db.query(AssessmentItem)
        .options(joinedload(AssessmentItem.standard_item), joinedload(AssessmentItem.owner))
        .filter(AssessmentItem.id == assessment_id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Control record not found.")
    if rec.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if rec.standard_item.item_type != "control":
        raise HTTPException(status_code=400, detail="SoA entries apply to Annex A controls.")

    applicability = payload.applicability
    new_status = payload.status
    if applicability == "excluded" or new_status == "not_applicable":
        applicability = "excluded"
        new_status = "not_applicable"
        if not payload.rationale.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Justification is required when excluding a control from the SoA.",
            )

    old_snap = {
        "applicability": rec.applicability,
        "status": rec.status,
        "rationale": rec.rationale or "",
    }
    rec.applicability = applicability
    rec.status = new_status
    rec.rationale = payload.rationale.strip()
    rec.updated_by_id = current_user.id
    record_audit_event(
        db,
        current_user,
        entity_type="soa_entry",
        entity_id=rec.standard_item.code,
        action="update_soa",
        old_value=old_snap,
        new_value={
            "applicability": rec.applicability,
            "status": rec.status,
            "rationale": rec.rationale,
        },
        details=f"Updated SoA entry for {rec.standard_item.code}",
    )
    db.commit()
    db.refresh(rec)

    return {
        "assessment_id": rec.id,
        "code": rec.standard_item.code,
        "theme": rec.standard_item.theme,
        "title": rec.standard_item.title,
        "applicability": rec.applicability,
        "status": rec.status,
        "rationale": rec.rationale,
        "updated_at": rec.updated_at,
    }
