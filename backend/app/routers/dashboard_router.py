from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from ..auth import require_permission
from ..database import get_db
from ..iso27001_data import EDITION
from ..models import (
    AssessmentItem,
    CorrectiveAction,
    EvidenceItem,
    InternalAudit,
    Nonconformity,
    Organization,
    PolicyDocument,
    RiskItem,
    RiskTreatmentAction,
    StandardItem,
    User,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard & Analytics"])


def compute_dashboard_data(org_id: int, db: Session) -> dict:
    org = db.query(Organization).filter(Organization.id == org_id).first()
    assessments = (
        db.query(AssessmentItem)
        .join(StandardItem, AssessmentItem.standard_item_id == StandardItem.id)
        .options(joinedload(AssessmentItem.standard_item))
        .filter(AssessmentItem.organization_id == org_id)
        .all()
    )

    weights = {
        "compliant": 1.0,
        "partially_compliant": 0.5,
        "non_compliant": 0.0,
        "not_yet_assessed": 0.0,
    }

    status_counts = {
        "compliant": 0,
        "partially_compliant": 0,
        "non_compliant": 0,
        "not_applicable": 0,
        "not_yet_assessed": 0,
    }

    applicable_sum = 0.0
    applicable_total = 0
    clause_sum = 0.0
    clause_applicable = 0
    control_sum = 0.0
    control_applicable = 0
    theme_breakdown = {}

    for rec in assessments:
        std = rec.standard_item
        if rec.status in status_counts:
            status_counts[rec.status] += 1

        is_excluded = rec.applicability == "excluded" or rec.status == "not_applicable"
        if not is_excluded:
            w = weights.get(rec.status, 0.0)
            applicable_sum += w
            applicable_total += 1
            if std.item_type == "clause":
                clause_sum += w
                clause_applicable += 1
            else:
                control_sum += w
                control_applicable += 1
                tb = theme_breakdown.setdefault(std.theme, {"total": 0, "score_sum": 0.0, "compliant": 0})
                tb["total"] += 1
                tb["score_sum"] += w
                if rec.status == "compliant":
                    tb["compliant"] += 1

    readiness_pct = round((applicable_sum / applicable_total) * 100, 1) if applicable_total else 0.0
    clauses_pct = round((clause_sum / clause_applicable) * 100, 1) if clause_applicable else 0.0
    controls_pct = round((control_sum / control_applicable) * 100, 1) if control_applicable else 0.0

    themes_out = {
        k: {
            "applicable": v["total"],
            "compliant": v["compliant"],
            "readiness_pct": round((v["score_sum"] / v["total"]) * 100, 1) if v["total"] else 0.0,
        }
        for k, v in theme_breakdown.items()
    }

    risks = db.query(RiskItem).filter(RiskItem.organization_id == org_id).all()
    risk_dist = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
    for r in risks:
        if r.risk_rating in risk_dist:
            risk_dist[r.risk_rating] += 1

    today = date.today()
    overdue_items = []

    cas = (
        db.query(CorrectiveAction)
        .options(joinedload(CorrectiveAction.owner))
        .filter(CorrectiveAction.organization_id == org_id)
        .all()
    )
    for ca in cas:
        if ca.due_date and ca.due_date < today and ca.status != "verified_closed":
            overdue_items.append({
                "type": "Corrective Action",
                "id": ca.id,
                "title": ca.title,
                "due_date": str(ca.due_date),
                "days_overdue": (today - ca.due_date).days,
                "owner": ca.owner.full_name if ca.owner else "Unassigned",
                "status": ca.status,
            })

    ncs = (
        db.query(Nonconformity)
        .options(joinedload(Nonconformity.owner))
        .filter(Nonconformity.organization_id == org_id)
        .all()
    )
    for nc in ncs:
        if nc.due_date and nc.due_date < today and nc.status != "closed":
            overdue_items.append({
                "type": "Nonconformity",
                "id": nc.id,
                "title": f"{nc.nc_code}: {nc.title}",
                "due_date": str(nc.due_date),
                "days_overdue": (today - nc.due_date).days,
                "owner": nc.owner.full_name if nc.owner else "Unassigned",
                "status": nc.status,
            })

    treatments = (
        db.query(RiskTreatmentAction)
        .options(joinedload(RiskTreatmentAction.owner))
        .filter(RiskTreatmentAction.organization_id == org_id)
        .all()
    )
    for t in treatments:
        if t.target_date and t.target_date < today and t.status != "completed":
            overdue_items.append({
                "type": "Risk Treatment",
                "id": t.id,
                "title": t.title,
                "due_date": str(t.target_date),
                "days_overdue": (today - t.target_date).days,
                "owner": t.owner.full_name if t.owner else "Unassigned",
                "status": t.status,
            })

    policies = (
        db.query(PolicyDocument)
        .options(joinedload(PolicyDocument.owner))
        .filter(PolicyDocument.organization_id == org_id)
        .all()
    )
    for p in policies:
        if p.next_review_date and p.next_review_date < today and p.status != "retired":
            overdue_items.append({
                "type": "Policy Review",
                "id": p.id,
                "title": f"{p.title} (v{p.version})",
                "due_date": str(p.next_review_date),
                "days_overdue": (today - p.next_review_date).days,
                "owner": p.owner.full_name if p.owner else "Unassigned",
                "status": p.status,
            })

    audits = db.query(InternalAudit).filter(InternalAudit.organization_id == org_id).all()
    evidence_count = db.query(EvidenceItem).filter(EvidenceItem.organization_id == org_id).count()

    return {
        "organization_name": org.name if org else "",
        "edition": EDITION,
        "readiness_pct": readiness_pct,
        "clauses_readiness_pct": clauses_pct,
        "controls_readiness_pct": controls_pct,
        "applicable_total": applicable_total,
        "status_counts": status_counts,
        "theme_breakdown": themes_out,
        "risk_summary": {
            "total": len(risks),
            "accepted_residual": sum(1 for r in risks if r.residual_accepted),
            "distribution": risk_dist,
        },
        "audit_summary": {
            "audits_total": len(audits),
            "audits_completed": sum(1 for a in audits if a.status == "completed"),
            "nonconformities_open": sum(1 for nc in ncs if nc.status != "closed"),
            "nonconformities_closed": sum(1 for nc in ncs if nc.status == "closed"),
            "corrective_actions_open": sum(1 for ca in cas if ca.status != "verified_closed"),
        },
        "evidence_count": evidence_count,
        "policy_count": len(policies),
        "overdue_count": len(overdue_items),
        "overdue_items": sorted(overdue_items, key=lambda x: x["days_overdue"], reverse=True),
        "disclaimer": (
            "Readiness indicator only: This percentage reflects internal ISMS implementation progress "
            "and audit preparation status. It does not constitute formal ISO/IEC 27001 certification, "
            "which can only be granted by an accredited certification body."
        ),
    }


@router.get("")
def get_dashboard(
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    return compute_dashboard_data(current_user.organization_id, db)
