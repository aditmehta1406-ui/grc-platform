from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from ..audit_logger import record_audit_event
from ..auth import has_permission, require_permission
from ..database import get_db
from ..iso27001_data import EDITION
from ..models import AssessmentItem, StandardItem, User
from ..schemas import AssessmentUpdate, ChecklistItemOut

router = APIRouter(prefix="/api/checklist", tags=["Clauses & Annex A Controls"])


def to_checklist_out(rec: AssessmentItem) -> ChecklistItemOut:
    std = rec.standard_item
    return ChecklistItemOut(
        assessment_id=rec.id,
        standard_item_id=std.id,
        code=std.code,
        edition=std.edition,
        item_type=std.item_type,
        theme=std.theme,
        title=std.title,
        summary=std.summary,
        objective=std.objective,
        guidance=std.guidance,
        evidence_suggestions=std.evidence_suggestions,
        applicability=rec.applicability,
        status=rec.status,
        rationale=rec.rationale or "",
        implementation_notes=rec.implementation_notes or "",
        reviewer_comments=rec.reviewer_comments or "",
        owner_user_id=rec.owner_user_id,
        owner_name=rec.owner.full_name if rec.owner else None,
        updated_by_name=rec.updated_by.full_name if rec.updated_by else None,
        updated_at=rec.updated_at,
    )


@router.get("")
def list_checklist(
    item_type: Optional[str] = Query(default=None, description="Filter by 'clause' or 'control'"),
    theme: Optional[str] = Query(default=None, description="Filter by theme name"),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(require_permission("checklist:read")),
    db: Session = Depends(get_db),
):
    all_records = (
        db.query(AssessmentItem)
        .join(StandardItem, AssessmentItem.standard_item_id == StandardItem.id)
        .options(
            joinedload(AssessmentItem.standard_item),
            joinedload(AssessmentItem.owner),
            joinedload(AssessmentItem.updated_by),
        )
        .filter(AssessmentItem.organization_id == current_user.organization_id)
        .order_by(StandardItem.sort_order.asc())
        .all()
    )

    control_theme_counts = {
        "Organisational": 0,
        "People": 0,
        "Physical": 0,
        "Technological": 0,
    }
    status_counts = {
        "compliant": 0,
        "partially_compliant": 0,
        "non_compliant": 0,
        "not_applicable": 0,
        "not_yet_assessed": 0,
    }
    clause_count = 0
    for rec in all_records:
        std = rec.standard_item
        if std.item_type == "control" and std.theme in control_theme_counts:
            control_theme_counts[std.theme] += 1
        elif std.item_type == "clause":
            clause_count += 1
        if rec.status in status_counts:
            status_counts[rec.status] += 1

    filtered = []
    q = search.strip().lower() if search else ""
    for rec in all_records:
        std = rec.standard_item
        if item_type and std.item_type != item_type:
            continue
        if theme and std.theme != theme:
            continue
        if status_filter and rec.status != status_filter:
            continue
        if q:
            hay = f"{std.code} {std.title} {std.summary} {std.theme}".lower()
            if q not in hay:
                continue
        filtered.append(to_checklist_out(rec))

    return {
        "edition": EDITION,
        "summary": {
            "clauses_total": clause_count,
            "controls_total": sum(control_theme_counts.values()),
            "control_themes": control_theme_counts,
            "status_counts": status_counts,
        },
        "items": filtered,
    }


@router.get("/{assessment_id}", response_model=ChecklistItemOut)
def get_checklist_item(
    assessment_id: int,
    current_user: User = Depends(require_permission("checklist:read")),
    db: Session = Depends(get_db),
):
    rec = (
        db.query(AssessmentItem)
        .options(
            joinedload(AssessmentItem.standard_item),
            joinedload(AssessmentItem.owner),
            joinedload(AssessmentItem.updated_by),
        )
        .filter(AssessmentItem.id == assessment_id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Assessment item not found.")
    if rec.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: record belongs to another organisation.")
    return to_checklist_out(rec)


@router.patch("/{assessment_id}", response_model=ChecklistItemOut)
def update_checklist_item(
    assessment_id: int,
    payload: AssessmentUpdate,
    current_user: User = Depends(require_permission("checklist:read")),
    db: Session = Depends(get_db),
):
    can_edit = has_permission(current_user, "checklist:write")
    can_comment = has_permission(current_user, "checklist:comment")
    if not can_edit and not can_comment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role is read-only and cannot modify checklist items.",
        )

    rec = (
        db.query(AssessmentItem)
        .options(
            joinedload(AssessmentItem.standard_item),
            joinedload(AssessmentItem.owner),
            joinedload(AssessmentItem.updated_by),
        )
        .filter(AssessmentItem.id == assessment_id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Assessment item not found.")
    if rec.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: record belongs to another organisation.")

    updates = payload.model_dump(exclude_unset=True)

    # Auditor can only update reviewer_comments
    if not can_edit and can_comment:
        disallowed = set(updates.keys()) - {"reviewer_comments"}
        if disallowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Auditors can only add or update reviewer comments on checklist items.",
            )

    new_status = updates.get("status", rec.status)
    new_applicability = updates.get("applicability", rec.applicability)
    new_rationale = updates.get("rationale", rec.rationale or "")

    # Synchronize applicability and status cleanly
    if "status" in updates and "applicability" not in updates:
        if new_status == "not_applicable":
            new_applicability = "excluded"
        elif rec.applicability == "excluded" and new_status != "not_applicable":
            new_applicability = "applicable"
    elif "applicability" in updates and "status" not in updates:
        if new_applicability == "excluded":
            new_status = "not_applicable"
        elif rec.status == "not_applicable" and new_applicability == "applicable":
            new_status = "not_yet_assessed"

    if new_status == "not_applicable" and new_applicability != "excluded":
        new_applicability = "excluded"
    if new_applicability == "excluded" and new_status != "not_applicable":
        new_status = "not_applicable"

    # G-04 strict check: cannot save Not Applicable / Excluded without rationale
    if (new_status == "not_applicable" or new_applicability == "excluded") and not (new_rationale or "").strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A rationale/justification is required when marking a clause or control as Not Applicable / Excluded.",
        )

    if "owner_user_id" in updates and updates["owner_user_id"] is not None:
        owner = (
            db.query(User)
            .filter(User.id == updates["owner_user_id"], User.organization_id == current_user.organization_id)
            .first()
        )
        if not owner:
            raise HTTPException(status_code=400, detail="Selected owner does not belong to your organisation.")
        rec.owner_user_id = owner.id
    elif "owner_user_id" in updates and updates["owner_user_id"] is None:
        rec.owner_user_id = None

    old_snap = {
        "status": rec.status,
        "applicability": rec.applicability,
        "rationale": rec.rationale or "",
        "owner_user_id": rec.owner_user_id,
    }

    if can_edit:
        rec.status = new_status
        rec.applicability = new_applicability
        if "rationale" in updates:
            rec.rationale = (updates["rationale"] or "").strip()
        if "implementation_notes" in updates:
            rec.implementation_notes = (updates["implementation_notes"] or "").strip()

    if can_comment and "reviewer_comments" in updates:
        rec.reviewer_comments = (updates["reviewer_comments"] or "").strip()

    rec.updated_by_id = current_user.id
    record_audit_event(
        db,
        current_user,
        entity_type="checklist_item",
        entity_id=rec.standard_item.code,
        action="update_assessment",
        old_value=old_snap,
        new_value={
            "status": rec.status,
            "applicability": rec.applicability,
            "rationale": rec.rationale or "",
            "owner_user_id": rec.owner_user_id,
        },
        details=f"Updated {rec.standard_item.code} ({rec.standard_item.title})",
    )
    db.commit()
    db.refresh(rec)
    return to_checklist_out(rec)
