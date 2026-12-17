from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from ..audit_logger import record_audit_event
from ..auth import has_permission, require_permission
from ..database import get_db
from ..models import AssessmentItem, EvidenceItem, EvidenceMapping, EvidenceVersion, User
from ..storage import EvidenceKeyError, read_stored_bytes, sanitize_filename, save_uploaded_bytes

router = APIRouter(prefix="/api/evidence", tags=["Evidence Management"])


def serialize_evidence(item: EvidenceItem) -> dict:
    mapped = []
    for m in item.mappings:
        ai = m.assessment_item
        if ai and ai.standard_item:
            mapped.append({
                "assessment_id": ai.id,
                "code": ai.standard_item.code,
                "title": ai.standard_item.title,
                "item_type": ai.standard_item.item_type,
            })
    versions = [
        {
            "id": v.id,
            "version_number": v.version_number,
            "original_filename": v.original_filename,
            "content_type": v.content_type,
            "file_size": v.file_size,
            "sha256_hash": v.sha256_hash,
            "is_encrypted": v.is_encrypted,
            "external_link": v.external_link,
            "version_notes": v.version_notes,
            "uploaded_by_name": v.uploaded_by.full_name if v.uploaded_by else None,
            "uploaded_at": v.uploaded_at,
        }
        for v in sorted(item.versions, key=lambda x: x.version_number, reverse=True)
    ]
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "collection_date": item.collection_date,
        "review_status": item.review_status,
        "reviewer_user_id": item.reviewer_user_id,
        "reviewer_name": item.reviewer.full_name if item.reviewer else None,
        "created_by_name": item.created_by.full_name if item.created_by else None,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "mapped_items": mapped,
        "version_count": len(versions),
        "versions": versions,
    }


def _parse_assessment_ids(raw: str) -> list[int]:
    if not raw:
        return []
    ids = []
    for part in raw.split(","):
        p = part.strip()
        if p.isdigit():
            ids.append(int(p))
    return list(dict.fromkeys(ids))


@router.get("")
def list_evidence(
    assessment_id: Optional[int] = None,
    current_user: User = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    query = (
        db.query(EvidenceItem)
        .options(
            joinedload(EvidenceItem.versions).joinedload(EvidenceVersion.uploaded_by),
            joinedload(EvidenceItem.mappings)
            .joinedload(EvidenceMapping.assessment_item)
            .joinedload(AssessmentItem.standard_item),
            joinedload(EvidenceItem.reviewer),
            joinedload(EvidenceItem.created_by),
        )
        .filter(EvidenceItem.organization_id == current_user.organization_id)
        .order_by(EvidenceItem.updated_at.desc(), EvidenceItem.id.desc())
    )
    items = query.all()
    if assessment_id is not None:
        items = [
            ev for ev in items
            if any(m.assessment_item_id == assessment_id for m in ev.mappings)
        ]
    return [serialize_evidence(ev) for ev in items]


@router.get("/{evidence_id}")
def get_evidence(
    evidence_id: int,
    current_user: User = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    ev = (
        db.query(EvidenceItem)
        .options(
            joinedload(EvidenceItem.versions).joinedload(EvidenceVersion.uploaded_by),
            joinedload(EvidenceItem.mappings)
            .joinedload(EvidenceMapping.assessment_item)
            .joinedload(AssessmentItem.standard_item),
            joinedload(EvidenceItem.reviewer),
            joinedload(EvidenceItem.created_by),
        )
        .filter(EvidenceItem.id == evidence_id)
        .first()
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    if ev.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: evidence belongs to another organisation.")
    return serialize_evidence(ev)


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_or_create_evidence(
    title: str = Form(...),
    description: str = Form(""),
    collection_date: Optional[str] = Form(None),
    assessment_item_ids: str = Form(""),
    version_notes: str = Form(""),
    external_link: str = Form(""),
    file: Optional[UploadFile] = File(None),
    current_user: User = Depends(require_permission("evidence:write")),
    db: Session = Depends(get_db),
):
    clean_title = title.strip()
    if len(clean_title) < 2:
        raise HTTPException(status_code=422, detail="Evidence title must be at least 2 characters.")
    if not file and not external_link.strip():
        raise HTTPException(status_code=422, detail="Please attach an evidence file or provide an external link.")

    parsed_date = None
    if collection_date and collection_date.strip():
        try:
            parsed_date = date.fromisoformat(collection_date.strip())
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid collection_date format (expected YYYY-MM-DD).")

    target_ids = _parse_assessment_ids(assessment_item_ids)
    if target_ids:
        valid_count = (
            db.query(AssessmentItem)
            .filter(
                AssessmentItem.id.in_(target_ids),
                AssessmentItem.organization_id == current_user.organization_id,
            )
            .count()
        )
        if valid_count != len(target_ids):
            raise HTTPException(status_code=403, detail="One or more mapped clauses/controls belong to another organisation.")

    # Check if an evidence record with the same title already exists in this org -> append version (G-05)
    existing = (
        db.query(EvidenceItem)
        .filter(
            EvidenceItem.organization_id == current_user.organization_id,
            EvidenceItem.title.ilike(clean_title),
        )
        .first()
    )

    if existing:
        evidence = existing
        if description.strip():
            evidence.description = description.strip()
        if parsed_date:
            evidence.collection_date = parsed_date
        next_version = max([v.version_number for v in evidence.versions], default=0) + 1
    else:
        evidence = EvidenceItem(
            organization_id=current_user.organization_id,
            title=clean_title,
            description=description.strip(),
            collection_date=parsed_date or date.today(),
            review_status="pending_review",
            created_by_id=current_user.id,
        )
        db.add(evidence)
        db.flush()
        next_version = 1

    existing_map_ids = {m.assessment_item_id for m in evidence.mappings}
    for aid in target_ids:
        if aid not in existing_map_ids:
            db.add(EvidenceMapping(evidence_id=evidence.id, assessment_item_id=aid))

    file_meta = {
        "original_filename": "",
        "stored_filename": "",
        "file_size": 0,
        "sha256_hash": "",
        "is_encrypted": False,
    }
    content_type = "text/plain"
    if file is not None:
        raw_bytes = await file.read()
        if len(raw_bytes) == 0:
            raise HTTPException(status_code=422, detail="Uploaded file cannot be empty.")
        if len(raw_bytes) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds 15 MB limit.")
        try:
            file_meta = save_uploaded_bytes(
                current_user.organization_id,
                file.filename or "evidence.bin",
                raw_bytes,
                encrypt=True,
            )
        except EvidenceKeyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        content_type = file.content_type or "application/octet-stream"

    ver = EvidenceVersion(
        evidence_id=evidence.id,
        version_number=next_version,
        original_filename=file_meta["original_filename"],
        stored_filename=file_meta["stored_filename"],
        content_type=content_type,
        file_size=file_meta["file_size"],
        sha256_hash=file_meta["sha256_hash"],
        is_encrypted=file_meta["is_encrypted"],
        external_link=external_link.strip(),
        version_notes=version_notes.strip() or f"Version {next_version}",
        uploaded_by_id=current_user.id,
    )
    db.add(ver)
    record_audit_event(
        db,
        current_user,
        entity_type="evidence",
        entity_id=evidence.id,
        action="upload_evidence",
        old_value=None,
        new_value={"title": evidence.title, "version": next_version, "encrypted": ver.is_encrypted},
        details=f"Uploaded evidence '{evidence.title}' v{next_version}",
    )
    db.commit()

    refreshed = (
        db.query(EvidenceItem)
        .options(
            joinedload(EvidenceItem.versions).joinedload(EvidenceVersion.uploaded_by),
            joinedload(EvidenceItem.mappings)
            .joinedload(EvidenceMapping.assessment_item)
            .joinedload(AssessmentItem.standard_item),
            joinedload(EvidenceItem.reviewer),
            joinedload(EvidenceItem.created_by),
        )
        .filter(EvidenceItem.id == evidence.id)
        .first()
    )
    return serialize_evidence(refreshed)


@router.post("/{evidence_id}/versions", status_code=status.HTTP_201_CREATED)
async def add_evidence_version(
    evidence_id: int,
    version_notes: str = Form(""),
    external_link: str = Form(""),
    file: Optional[UploadFile] = File(None),
    current_user: User = Depends(require_permission("evidence:write")),
    db: Session = Depends(get_db),
):
    evidence = (
        db.query(EvidenceItem)
        .options(joinedload(EvidenceItem.versions))
        .filter(EvidenceItem.id == evidence_id)
        .first()
    )
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    if evidence.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: evidence belongs to another organisation.")
    if not file and not external_link.strip():
        raise HTTPException(status_code=422, detail="Provide a file or external link for the new version.")

    next_version = max([v.version_number for v in evidence.versions], default=0) + 1
    file_meta = {
        "original_filename": "",
        "stored_filename": "",
        "file_size": 0,
        "sha256_hash": "",
        "is_encrypted": False,
    }
    content_type = "text/plain"
    if file is not None:
        raw_bytes = await file.read()
        if len(raw_bytes) == 0:
            raise HTTPException(status_code=422, detail="Uploaded file cannot be empty.")
        if len(raw_bytes) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds 15 MB limit.")
        try:
            file_meta = save_uploaded_bytes(
                current_user.organization_id,
                file.filename or "evidence.bin",
                raw_bytes,
                encrypt=True,
            )
        except EvidenceKeyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        content_type = file.content_type or "application/octet-stream"

    ver = EvidenceVersion(
        evidence_id=evidence.id,
        version_number=next_version,
        original_filename=file_meta["original_filename"],
        stored_filename=file_meta["stored_filename"],
        content_type=content_type,
        file_size=file_meta["file_size"],
        sha256_hash=file_meta["sha256_hash"],
        is_encrypted=file_meta["is_encrypted"],
        external_link=external_link.strip(),
        version_notes=version_notes.strip() or f"Version {next_version}",
        uploaded_by_id=current_user.id,
    )
    db.add(ver)
    record_audit_event(
        db,
        current_user,
        entity_type="evidence",
        entity_id=evidence.id,
        action="upload_evidence",
        old_value=None,
        new_value={"title": evidence.title, "version": next_version, "encrypted": ver.is_encrypted},
        details=f"Uploaded evidence '{evidence.title}' v{next_version}",
    )
    db.commit()

    refreshed = (
        db.query(EvidenceItem)
        .options(
            joinedload(EvidenceItem.versions).joinedload(EvidenceVersion.uploaded_by),
            joinedload(EvidenceItem.mappings)
            .joinedload(EvidenceMapping.assessment_item)
            .joinedload(AssessmentItem.standard_item),
            joinedload(EvidenceItem.reviewer),
            joinedload(EvidenceItem.created_by),
        )
        .filter(EvidenceItem.id == evidence.id)
        .first()
    )
    return serialize_evidence(refreshed)


@router.get("/{evidence_id}/versions/{version_id}/download")
def download_evidence_version(
    evidence_id: int,
    version_id: int,
    current_user: User = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    evidence = db.query(EvidenceItem).filter(EvidenceItem.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    if evidence.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied: evidence belongs to another organisation.")

    ver = (
        db.query(EvidenceVersion)
        .filter(EvidenceVersion.id == version_id, EvidenceVersion.evidence_id == evidence_id)
        .first()
    )
    if not ver or not ver.stored_filename:
        raise HTTPException(status_code=404, detail="Evidence file version not found.")

    try:
        raw = read_stored_bytes(evidence.organization_id, ver.stored_filename, ver.is_encrypted)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Encrypted file missing on disk.")
    except EvidenceKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    safe_dl_name = sanitize_filename(ver.original_filename or "evidence.bin")
    return Response(
        content=raw,
        media_type=ver.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="v{ver.version_number}_{safe_dl_name}"'
        },
    )


@router.patch("/{evidence_id}/review")
def review_evidence(
    evidence_id: int,
    review_status: str,
    current_user: User = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    if not (has_permission(current_user, "checklist:comment") or has_permission(current_user, "evidence:write")):
        raise HTTPException(status_code=403, detail="Not permitted to review evidence.")
    if review_status not in {"pending_review", "approved", "needs_update"}:
        raise HTTPException(status_code=422, detail="Invalid review_status.")
    evidence = db.query(EvidenceItem).filter(EvidenceItem.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence item not found.")
    if evidence.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    evidence.review_status = review_status
    evidence.reviewer_user_id = current_user.id
    db.commit()
    return {"id": evidence.id, "review_status": evidence.review_status, "reviewer_name": current_user.full_name}
