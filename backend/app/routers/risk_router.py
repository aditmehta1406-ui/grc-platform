from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from ..audit_logger import record_audit_event
from ..auth import has_permission, require_permission
from ..database import get_db
from ..models import RiskItem, RiskTreatmentAction, User
from ..schemas import (
    ResidualAcceptanceRequest,
    RiskCreate,
    RiskUpdate,
    TreatmentCreate,
    TreatmentUpdate,
)

router = APIRouter(prefix="/api/risks", tags=["Risk Register & Treatment Plan"])

RISK_FORMULA_TEXT = "Score = Likelihood (1-5) x Impact (1-5) | 1-4: Low, 5-11: Medium, 12-20: High, 21-25: Critical"


def compute_risk_rating(likelihood: int, impact: int) -> tuple[int, str]:
    score = int(likelihood) * int(impact)
    if score <= 4:
        rating = "Low"
    elif score <= 11:
        rating = "Medium"
    elif score <= 20:
        rating = "High"
    else:
        rating = "Critical"
    return score, rating


def serialize_treatment(t: RiskTreatmentAction) -> dict:
    return {
        "id": t.id,
        "risk_id": t.risk_id,
        "title": t.title,
        "description": t.description,
        "selected_controls": t.selected_controls or [],
        "owner_user_id": t.owner_user_id,
        "owner_name": t.owner.full_name if t.owner else None,
        "target_date": t.target_date,
        "progress_pct": t.progress_pct,
        "status": t.status,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
    }


def serialize_risk(r: RiskItem) -> dict:
    return {
        "id": r.id,
        "risk_code": r.risk_code,
        "title": r.title,
        "asset": r.asset,
        "threat": r.threat,
        "vulnerability": r.vulnerability,
        "likelihood": r.likelihood,
        "impact": r.impact,
        "risk_score": r.risk_score,
        "risk_rating": r.risk_rating,
        "risk_owner_id": r.risk_owner_id,
        "risk_owner_name": r.risk_owner.full_name if r.risk_owner else None,
        "treatment_decision": r.treatment_decision,
        "status": r.status,
        "linked_control_codes": r.linked_control_codes or [],
        "residual_likelihood": r.residual_likelihood,
        "residual_impact": r.residual_impact,
        "residual_score": r.residual_score,
        "residual_rating": r.residual_rating,
        "residual_accepted": r.residual_accepted,
        "residual_acceptance_notes": r.residual_acceptance_notes or "",
        "residual_approver_id": r.residual_approver_id,
        "residual_approver_name": r.residual_approver.full_name if r.residual_approver else None,
        "residual_accepted_at": r.residual_accepted_at,
        "treatments": [serialize_treatment(t) for t in r.treatments],
        "created_at": r.created_at,
        "updated_at": r.updated_at,
    }


@router.get("")
def list_risks(
    current_user: User = Depends(require_permission("risk:read")),
    db: Session = Depends(get_db),
):
    risks = (
        db.query(RiskItem)
        .options(
            joinedload(RiskItem.risk_owner),
            joinedload(RiskItem.residual_approver),
            joinedload(RiskItem.treatments).joinedload(RiskTreatmentAction.owner),
        )
        .filter(RiskItem.organization_id == current_user.organization_id)
        .order_by(RiskItem.risk_score.desc(), RiskItem.id.asc())
        .all()
    )
    return {
        "formula": RISK_FORMULA_TEXT,
        "items": [serialize_risk(r) for r in risks],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_risk(
    payload: RiskCreate,
    current_user: User = Depends(require_permission("risk:write")),
    db: Session = Depends(get_db),
):
    if payload.risk_owner_id:
        owner = (
            db.query(User)
            .filter(User.id == payload.risk_owner_id, User.organization_id == current_user.organization_id)
            .first()
        )
        if not owner:
            raise HTTPException(status_code=400, detail="Risk owner must belong to your organisation.")

    count = db.query(RiskItem).filter(RiskItem.organization_id == current_user.organization_id).count()
    risk_code = f"RSK-{count + 1:03d}"
    score, rating = compute_risk_rating(payload.likelihood, payload.impact)

    risk = RiskItem(
        organization_id=current_user.organization_id,
        risk_code=risk_code,
        title=payload.title.strip(),
        asset=payload.asset.strip(),
        threat=payload.threat.strip(),
        vulnerability=payload.vulnerability.strip(),
        likelihood=payload.likelihood,
        impact=payload.impact,
        risk_score=score,
        risk_rating=rating,
        risk_owner_id=payload.risk_owner_id,
        treatment_decision=payload.treatment_decision,
        status="open",
        linked_control_codes=payload.linked_control_codes,
        created_by_id=current_user.id,
    )
    db.add(risk)
    db.flush()
    record_audit_event(
        db,
        current_user,
        entity_type="risk",
        entity_id=risk.risk_code,
        action="create_risk",
        old_value=None,
        new_value={"title": risk.title, "risk_score": score, "risk_rating": rating, "treatment_decision": risk.treatment_decision},
        details=f"Created risk {risk.risk_code}: {risk.title}",
    )
    db.commit()

    refreshed = (
        db.query(RiskItem)
        .options(
            joinedload(RiskItem.risk_owner),
            joinedload(RiskItem.residual_approver),
            joinedload(RiskItem.treatments).joinedload(RiskTreatmentAction.owner),
        )
        .filter(RiskItem.id == risk.id)
        .first()
    )
    return serialize_risk(refreshed)


@router.get("/{risk_id}")
def get_risk(
    risk_id: int,
    current_user: User = Depends(require_permission("risk:read")),
    db: Session = Depends(get_db),
):
    risk = (
        db.query(RiskItem)
        .options(
            joinedload(RiskItem.risk_owner),
            joinedload(RiskItem.residual_approver),
            joinedload(RiskItem.treatments).joinedload(RiskTreatmentAction.owner),
        )
        .filter(RiskItem.id == risk_id)
        .first()
    )
    if not risk:
        raise HTTPException(status_code=404, detail="Risk not found.")
    if risk.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: risk belongs to another organisation.")
    return serialize_risk(risk)


@router.patch("/{risk_id}")
def update_risk(
    risk_id: int,
    payload: RiskUpdate,
    current_user: User = Depends(require_permission("risk:write")),
    db: Session = Depends(get_db),
):
    risk = (
        db.query(RiskItem)
        .options(
            joinedload(RiskItem.risk_owner),
            joinedload(RiskItem.residual_approver),
            joinedload(RiskItem.treatments).joinedload(RiskTreatmentAction.owner),
        )
        .filter(RiskItem.id == risk_id)
        .first()
    )
    if not risk:
        raise HTTPException(status_code=404, detail="Risk not found.")
    if risk.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: risk belongs to another organisation.")

    updates = payload.model_dump(exclude_unset=True)
    if "risk_owner_id" in updates and updates["risk_owner_id"] is not None:
        owner = (
            db.query(User)
            .filter(User.id == updates["risk_owner_id"], User.organization_id == current_user.organization_id)
            .first()
        )
        if not owner:
            raise HTTPException(status_code=400, detail="Risk owner must belong to your organisation.")

    old_snap = {
        "likelihood": risk.likelihood,
        "impact": risk.impact,
        "risk_score": risk.risk_score,
        "risk_rating": risk.risk_rating,
        "treatment_decision": risk.treatment_decision,
        "status": risk.status,
    }
    for field, val in updates.items():
        setattr(risk, field, val)

    score, rating = compute_risk_rating(risk.likelihood, risk.impact)
    risk.risk_score = score
    risk.risk_rating = rating
    record_audit_event(
        db,
        current_user,
        entity_type="risk",
        entity_id=risk.risk_code,
        action="update_risk",
        old_value=old_snap,
        new_value={
            "likelihood": risk.likelihood,
            "impact": risk.impact,
            "risk_score": risk.risk_score,
            "risk_rating": risk.risk_rating,
            "treatment_decision": risk.treatment_decision,
            "status": risk.status,
        },
        details=f"Updated risk {risk.risk_code}",
    )
    db.commit()
    db.refresh(risk)
    return serialize_risk(risk)


@router.post("/{risk_id}/treatments", status_code=status.HTTP_201_CREATED)
def add_treatment_action(
    risk_id: int,
    payload: TreatmentCreate,
    current_user: User = Depends(require_permission("risk:read")),
    db: Session = Depends(get_db),
):
    if not (has_permission(current_user, "risk:write") or has_permission(current_user, "risk:update_treatment")):
        raise HTTPException(status_code=403, detail="Your role cannot create treatment actions.")

    risk = db.query(RiskItem).filter(RiskItem.id == risk_id).first()
    if not risk:
        raise HTTPException(status_code=404, detail="Risk not found.")
    if risk.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    if payload.owner_user_id:
        owner = (
            db.query(User)
            .filter(User.id == payload.owner_user_id, User.organization_id == current_user.organization_id)
            .first()
        )
        if not owner:
            raise HTTPException(status_code=400, detail="Treatment owner must belong to your organisation.")

    action = RiskTreatmentAction(
        organization_id=current_user.organization_id,
        risk_id=risk.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        selected_controls=payload.selected_controls,
        owner_user_id=payload.owner_user_id or current_user.id,
        target_date=payload.target_date,
        progress_pct=payload.progress_pct,
        status=payload.status,
    )
    db.add(action)
    if risk.status == "open":
        risk.status = "in_treatment"
    db.commit()
    db.refresh(action)
    return serialize_treatment(action)


@router.patch("/{risk_id}/treatments/{action_id}")
def update_treatment_action(
    risk_id: int,
    action_id: int,
    payload: TreatmentUpdate,
    current_user: User = Depends(require_permission("risk:read")),
    db: Session = Depends(get_db),
):
    if not (has_permission(current_user, "risk:write") or has_permission(current_user, "risk:update_treatment")):
        raise HTTPException(status_code=403, detail="Your role cannot update treatment actions.")

    action = (
        db.query(RiskTreatmentAction)
        .options(joinedload(RiskTreatmentAction.owner))
        .filter(RiskTreatmentAction.id == action_id, RiskTreatmentAction.risk_id == risk_id)
        .first()
    )
    if not action:
        raise HTTPException(status_code=404, detail="Treatment action not found.")
    if action.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    updates = payload.model_dump(exclude_unset=True)
    if "owner_user_id" in updates and updates["owner_user_id"] is not None:
        owner = (
            db.query(User)
            .filter(User.id == updates["owner_user_id"], User.organization_id == current_user.organization_id)
            .first()
        )
        if not owner:
            raise HTTPException(status_code=400, detail="Owner must belong to your organisation.")

    for k, v in updates.items():
        setattr(action, k, v)
    if action.progress_pct == 100 and action.status != "completed":
        action.status = "completed"
    db.commit()
    db.refresh(action)
    return serialize_treatment(action)


@router.post("/{risk_id}/accept-residual")
def accept_residual_risk(
    risk_id: int,
    payload: ResidualAcceptanceRequest,
    current_user: User = Depends(require_permission("risk:approve_residual")),
    db: Session = Depends(get_db),
):
    risk = (
        db.query(RiskItem)
        .options(
            joinedload(RiskItem.risk_owner),
            joinedload(RiskItem.residual_approver),
            joinedload(RiskItem.treatments).joinedload(RiskTreatmentAction.owner),
        )
        .filter(RiskItem.id == risk_id)
        .first()
    )
    if not risk:
        raise HTTPException(status_code=404, detail="Risk not found.")
    if risk.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    r_score, r_rating = compute_risk_rating(payload.residual_likelihood, payload.residual_impact)
    risk.residual_likelihood = payload.residual_likelihood
    risk.residual_impact = payload.residual_impact
    risk.residual_score = r_score
    risk.residual_rating = r_rating
    risk.residual_accepted = True
    risk.residual_acceptance_notes = payload.acceptance_notes.strip()
    risk.residual_approver_id = current_user.id
    risk.residual_accepted_at = datetime.now(timezone.utc)
    risk.status = "accepted"

    record_audit_event(
        db,
        current_user,
        entity_type="risk",
        entity_id=risk.risk_code,
        action="accept_residual_risk",
        old_value={"residual_accepted": False},
        new_value={"residual_accepted": True, "residual_score": r_score, "residual_rating": r_rating},
        details=f"Accepted residual risk for {risk.risk_code} ({r_score} {r_rating})",
    )
    db.commit()
    db.refresh(risk)
    return serialize_risk(risk)
