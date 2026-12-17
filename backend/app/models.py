from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    industry = Column(String(120), default="Technology")
    size = Column(String(80), default="50-250 employees")
    country = Column(String(100), default="Global")
    website = Column(String(200), default="")
    standard_edition = Column(String(64), default="ISO/IEC 27001:2022", nullable=False)
    scope_statement = Column(Text, default="")
    scope_boundaries = Column(Text, default="")
    business_units = Column(JSON, default=list)
    locations = Column(JSON, default=list)
    interested_parties = Column(JSON, default=list)
    key_contacts = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    users = relationship("User", back_populates="organization")
    assessments = relationship("AssessmentItem", back_populates="organization")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    email = Column(String(200), unique=True, nullable=False, index=True)
    full_name = Column(String(150), nullable=False)
    role = Column(String(50), nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    organization = relationship("Organization", back_populates="users")


class StandardItem(Base):
    __tablename__ = "standard_items"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, nullable=False, index=True)
    edition = Column(String(64), nullable=False, default="ISO/IEC 27001:2022")
    item_type = Column(String(20), nullable=False)
    theme = Column(String(64), nullable=False)
    title = Column(String(255), nullable=False)
    summary = Column(Text, nullable=False)
    objective = Column(Text, nullable=False)
    guidance = Column(Text, nullable=False)
    evidence_suggestions = Column(Text, nullable=False)
    sort_order = Column(Integer, nullable=False, default=0)


class AssessmentItem(Base):
    __tablename__ = "assessment_items"
    __table_args__ = (
        UniqueConstraint("organization_id", "standard_item_id", name="uq_org_std_item"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    standard_item_id = Column(Integer, ForeignKey("standard_items.id"), nullable=False, index=True)
    applicability = Column(String(30), nullable=False, default="applicable")
    status = Column(String(30), nullable=False, default="not_yet_assessed")
    rationale = Column(Text, default="")
    implementation_notes = Column(Text, default="")
    reviewer_comments = Column(Text, default="")
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    organization = relationship("Organization", back_populates="assessments")
    standard_item = relationship("StandardItem")
    owner = relationship("User", foreign_keys=[owner_user_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, default="")
    collection_date = Column(Date, nullable=True)
    reviewer_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    review_status = Column(String(40), default="pending_review")  # pending_review | approved | needs_update
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    versions = relationship(
        "EvidenceVersion",
        back_populates="evidence",
        order_by="EvidenceVersion.version_number.desc()",
        cascade="all, delete-orphan",
    )
    mappings = relationship(
        "EvidenceMapping",
        back_populates="evidence",
        cascade="all, delete-orphan",
    )
    reviewer = relationship("User", foreign_keys=[reviewer_user_id])
    created_by = relationship("User", foreign_keys=[created_by_id])


class EvidenceMapping(Base):
    __tablename__ = "evidence_mappings"
    __table_args__ = (
        UniqueConstraint("evidence_id", "assessment_item_id", name="uq_evidence_assessment"),
    )

    id = Column(Integer, primary_key=True, index=True)
    evidence_id = Column(Integer, ForeignKey("evidence_items.id"), nullable=False, index=True)
    assessment_item_id = Column(Integer, ForeignKey("assessment_items.id"), nullable=False, index=True)

    evidence = relationship("EvidenceItem", back_populates="mappings")
    assessment_item = relationship("AssessmentItem")


class EvidenceVersion(Base):
    __tablename__ = "evidence_versions"

    id = Column(Integer, primary_key=True, index=True)
    evidence_id = Column(Integer, ForeignKey("evidence_items.id"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False, default=1)
    original_filename = Column(String(255), default="")
    stored_filename = Column(String(255), default="")
    content_type = Column(String(120), default="application/octet-stream")
    file_size = Column(Integer, default=0)
    sha256_hash = Column(String(64), default="")
    is_encrypted = Column(Boolean, default=False)
    external_link = Column(String(500), default="")
    version_notes = Column(Text, default="")
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow)

    evidence = relationship("EvidenceItem", back_populates="versions")
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_id])


class RiskItem(Base):
    __tablename__ = "risk_items"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    risk_code = Column(String(30), nullable=False)
    title = Column(String(255), nullable=False)
    asset = Column(String(200), nullable=False)
    threat = Column(String(255), nullable=False)
    vulnerability = Column(String(255), nullable=False)
    likelihood = Column(Integer, nullable=False)
    impact = Column(Integer, nullable=False)
    risk_score = Column(Integer, nullable=False)
    risk_rating = Column(String(30), nullable=False)
    risk_owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    treatment_decision = Column(String(40), nullable=False, default="mitigate")
    status = Column(String(40), nullable=False, default="open")
    linked_control_codes = Column(JSON, default=list)

    residual_likelihood = Column(Integer, nullable=True)
    residual_impact = Column(Integer, nullable=True)
    residual_score = Column(Integer, nullable=True)
    residual_rating = Column(String(30), nullable=True)
    residual_accepted = Column(Boolean, default=False)
    residual_acceptance_notes = Column(Text, default="")
    residual_approver_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    residual_accepted_at = Column(DateTime(timezone=True), nullable=True)

    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    risk_owner = relationship("User", foreign_keys=[risk_owner_id])
    residual_approver = relationship("User", foreign_keys=[residual_approver_id])
    treatments = relationship(
        "RiskTreatmentAction",
        back_populates="risk",
        cascade="all, delete-orphan",
    )


class RiskTreatmentAction(Base):
    __tablename__ = "risk_treatment_actions"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    risk_id = Column(Integer, ForeignKey("risk_items.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, default="")
    selected_controls = Column(JSON, default=list)
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    target_date = Column(Date, nullable=True)
    progress_pct = Column(Integer, default=0)
    status = Column(String(40), default="planned")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    risk = relationship("RiskItem", back_populates="treatments")
    owner = relationship("User", foreign_keys=[owner_user_id])


class PolicyDocument(Base):
    __tablename__ = "policy_documents"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False)
    version = Column(String(30), default="1.0")
    status = Column(String(40), default="draft")  # draft | in_review | approved | retired
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approver_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    effective_date = Column(Date, nullable=True)
    next_review_date = Column(Date, nullable=True)
    summary = Column(Text, default="")
    content = Column(Text, default="")
    linked_controls = Column(JSON, default=list)
    file_name = Column(String(255), default="")
    stored_filename = Column(String(255), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner = relationship("User", foreign_keys=[owner_user_id])
    approver = relationship("User", foreign_keys=[approver_user_id])


class InternalAudit(Base):
    __tablename__ = "internal_audits"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    audit_code = Column(String(30), nullable=False)
    title = Column(String(255), nullable=False)
    scope = Column(Text, default="")
    criteria = Column(String(255), default="ISO/IEC 27001:2022 Clauses 4-10 & Annex A")
    lead_auditor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    scheduled_date = Column(Date, nullable=True)
    status = Column(String(40), default="planned")  # planned | in_progress | completed
    checklist_items = Column(JSON, default=list)
    findings_summary = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    lead_auditor = relationship("User", foreign_keys=[lead_auditor_id])
    nonconformities = relationship("Nonconformity", back_populates="audit")


class Nonconformity(Base):
    __tablename__ = "nonconformities"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    audit_id = Column(Integer, ForeignKey("internal_audits.id"), nullable=True, index=True)
    nc_code = Column(String(30), nullable=False)
    title = Column(String(255), nullable=False)
    severity = Column(String(30), default="minor")  # major | minor | observation
    clause_or_control_code = Column(String(30), default="")
    description = Column(Text, default="")
    root_cause = Column(Text, default="")
    containment_notes = Column(Text, default="")
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    due_date = Column(Date, nullable=True)
    status = Column(String(40), default="open")  # open | in_progress | pending_verification | closed
    closed_at = Column(DateTime(timezone=True), nullable=True)
    closed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    audit = relationship("InternalAudit", back_populates="nonconformities")
    owner = relationship("User", foreign_keys=[owner_user_id])
    closed_by = relationship("User", foreign_keys=[closed_by_id])
    corrective_actions = relationship(
        "CorrectiveAction",
        back_populates="nonconformity",
        cascade="all, delete-orphan",
    )


class CorrectiveAction(Base):
    __tablename__ = "corrective_actions"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    nonconformity_id = Column(Integer, ForeignKey("nonconformities.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    action_plan = Column(Text, default="")
    root_cause_notes = Column(Text, default="")
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    due_date = Column(Date, nullable=True)
    status = Column(String(40), default="open")  # open | in_progress | implemented | verified_closed
    effectiveness_check_notes = Column(Text, default="")
    effectiveness_verified = Column(Boolean, default=False)
    verified_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    nonconformity = relationship("Nonconformity", back_populates="corrective_actions")
    owner = relationship("User", foreign_keys=[owner_user_id])
    verified_by = relationship("User", foreign_keys=[verified_by_id])


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_name = Column(String(150), nullable=False)
    actor_email = Column(String(200), nullable=False)
    actor_role = Column(String(50), nullable=False)
    entity_type = Column(String(60), nullable=False, index=True)
    entity_id = Column(String(60), nullable=False)
    action = Column(String(60), nullable=False)
    old_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    details = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(120), primary_key=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
