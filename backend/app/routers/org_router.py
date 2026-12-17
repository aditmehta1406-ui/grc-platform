from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..audit_logger import record_audit_event
from ..auth import require_permission
from ..database import get_db
from ..models import Organization, User
from ..schemas import OrganizationOut, OrganizationUpdate

router = APIRouter(prefix="/api/organization", tags=["Organisation Onboarding"])


@router.get("", response_model=OrganizationOut)
def get_organization(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisation workspace not found.")
    return org


@router.put("", response_model=OrganizationOut)
def update_organization(
    payload: OrganizationUpdate,
    current_user: User = Depends(require_permission("org:write")),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisation workspace not found.")

    old_snap = {"name": org.name, "scope_statement": org.scope_statement, "standard_edition": org.standard_edition}
    org.name = payload.name
    org.industry = payload.industry.strip()
    org.size = payload.size.strip()
    org.country = payload.country.strip()
    org.website = payload.website.strip()
    org.standard_edition = payload.standard_edition.strip() or "ISO/IEC 27001:2022"
    org.scope_statement = payload.scope_statement
    org.scope_boundaries = payload.scope_boundaries.strip()
    org.business_units = [bu.model_dump() for bu in payload.business_units]
    org.locations = [loc.model_dump() for loc in payload.locations]
    org.interested_parties = [ip.model_dump() for ip in payload.interested_parties]
    org.key_contacts = [kc.model_dump() for kc in payload.key_contacts]

    record_audit_event(
        db,
        current_user,
        entity_type="organization",
        entity_id=org.id,
        action="update_onboarding",
        old_value=old_snap,
        new_value={"name": org.name, "scope_statement": org.scope_statement, "standard_edition": org.standard_edition},
        details="Updated organisation profile and ISMS scope",
    )
    db.commit()
    db.refresh(org)
    return org
