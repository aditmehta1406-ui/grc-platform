from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

RoleType = Literal["administrator", "compliance_manager", "control_owner", "auditor", "management"]
StatusType = Literal["compliant", "partially_compliant", "non_compliant", "not_applicable", "not_yet_assessed"]
ApplicabilityType = Literal["applicable", "excluded"]
TreatmentDecisionType = Literal["mitigate", "accept", "transfer", "avoid"]
TreatmentStatusType = Literal["planned", "in_progress", "completed"]
PolicyStatusType = Literal["draft", "in_review", "approved", "retired"]


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    password: str = Field(..., min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    organization_id: int
    organization_name: str
    email: str
    full_name: str
    role: str
    role_label: str
    permissions: List[str]
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserSummaryOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    role_label: str
    is_active: bool


class UserCreateRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    full_name: str = Field(..., min_length=2, max_length=150)
    role: RoleType
    password: str = Field(..., min_length=8, max_length=128)


class BootstrapAdminRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    full_name: str = Field(default="ISMS Administrator", min_length=2, max_length=150)
    organization_name: str = Field(default="My Organisation", min_length=2, max_length=200)
    password: str = Field(..., min_length=10, max_length=128)


class UserUpdateRequest(BaseModel):
    role: Optional[RoleType] = None
    is_active: Optional[bool] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)


class BusinessUnitItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    lead: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=500)


class LocationItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    address: str = Field(default="", max_length=300)
    type: str = Field(default="Office", max_length=80)


class InterestedPartyItem(BaseModel):
    party: str = Field(..., min_length=1, max_length=150)
    category: str = Field(default="Customer", max_length=80)
    requirements: str = Field(default="", max_length=500)


class KeyContactItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    role: str = Field(default="", max_length=120)
    email: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=50)


class OrganizationOut(BaseModel):
    id: int
    name: str
    industry: str
    size: str
    country: str
    website: str
    standard_edition: str
    scope_statement: str
    scope_boundaries: str
    business_units: List[dict]
    locations: List[dict]
    interested_parties: List[dict]
    key_contacts: List[dict]
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OrganizationUpdate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    industry: str = Field(default="Technology", max_length=120)
    size: str = Field(default="50-250 employees", max_length=80)
    country: str = Field(default="Global", max_length=100)
    website: str = Field(default="", max_length=200)
    standard_edition: str = Field(default="ISO/IEC 27001:2022", max_length=64)
    scope_statement: str = Field(..., min_length=3, max_length=5000)
    scope_boundaries: str = Field(default="", max_length=5000)
    business_units: List[BusinessUnitItem] = Field(default_factory=list)
    locations: List[LocationItem] = Field(default_factory=list)
    interested_parties: List[InterestedPartyItem] = Field(default_factory=list)
    key_contacts: List[KeyContactItem] = Field(default_factory=list)

    @field_validator("name", "scope_statement")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field cannot be blank.")
        return v.strip()


class AssessmentUpdate(BaseModel):
    applicability: Optional[ApplicabilityType] = None
    status: Optional[StatusType] = None
    rationale: Optional[str] = Field(default=None, max_length=3000)
    implementation_notes: Optional[str] = Field(default=None, max_length=5000)
    reviewer_comments: Optional[str] = Field(default=None, max_length=3000)
    owner_user_id: Optional[int] = None

    @model_validator(mode="after")
    def validate_na_rationale(self):
        if self.status == "not_applicable" or self.applicability == "excluded":
            if self.rationale is not None and not self.rationale.strip():
                raise ValueError("Rationale is required when marking a clause or control as Not Applicable / Excluded.")
        return self


class ChecklistItemOut(BaseModel):
    assessment_id: int
    standard_item_id: int
    code: str
    edition: str
    item_type: str
    theme: str
    title: str
    summary: str
    objective: str
    guidance: str
    evidence_suggestions: str
    applicability: str
    status: str
    rationale: str
    implementation_notes: str
    reviewer_comments: str
    owner_user_id: Optional[int] = None
    owner_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    updated_at: Optional[datetime] = None


# --- V2 Schemas ---

class RiskCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    asset: str = Field(..., min_length=2, max_length=200)
    threat: str = Field(..., min_length=2, max_length=255)
    vulnerability: str = Field(..., min_length=2, max_length=255)
    likelihood: int = Field(..., ge=1, le=5)
    impact: int = Field(..., ge=1, le=5)
    risk_owner_id: Optional[int] = None
    treatment_decision: TreatmentDecisionType = "mitigate"
    linked_control_codes: List[str] = Field(default_factory=list)


class RiskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    asset: Optional[str] = Field(default=None, min_length=2, max_length=200)
    threat: Optional[str] = Field(default=None, min_length=2, max_length=255)
    vulnerability: Optional[str] = Field(default=None, min_length=2, max_length=255)
    likelihood: Optional[int] = Field(default=None, ge=1, le=5)
    impact: Optional[int] = Field(default=None, ge=1, le=5)
    risk_owner_id: Optional[int] = None
    treatment_decision: Optional[TreatmentDecisionType] = None
    status: Optional[Literal["open", "in_treatment", "accepted", "closed"]] = None
    linked_control_codes: Optional[List[str]] = None


class TreatmentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(default="", max_length=3000)
    selected_controls: List[str] = Field(default_factory=list)
    owner_user_id: Optional[int] = None
    target_date: Optional[date] = None
    progress_pct: int = Field(default=0, ge=0, le=100)
    status: TreatmentStatusType = "planned"


class TreatmentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, max_length=3000)
    selected_controls: Optional[List[str]] = None
    owner_user_id: Optional[int] = None
    target_date: Optional[date] = None
    progress_pct: Optional[int] = Field(default=None, ge=0, le=100)
    status: Optional[TreatmentStatusType] = None


class ResidualAcceptanceRequest(BaseModel):
    residual_likelihood: int = Field(..., ge=1, le=5)
    residual_impact: int = Field(..., ge=1, le=5)
    acceptance_notes: str = Field(..., min_length=3, max_length=3000)


class SoAEntryUpdate(BaseModel):
    applicability: ApplicabilityType
    status: StatusType
    rationale: str = Field(default="", max_length=3000)

    @model_validator(mode="after")
    def check_justification(self):
        if (self.applicability == "excluded" or self.status == "not_applicable") and not self.rationale.strip():
            raise ValueError("Justification is required when excluding a control from the Statement of Applicability.")
        return self


class PolicyCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    category: str = Field(..., min_length=2, max_length=100)
    version: str = Field(default="1.0", max_length=30)
    status: PolicyStatusType = "draft"
    owner_user_id: Optional[int] = None
    approver_user_id: Optional[int] = None
    effective_date: Optional[date] = None
    next_review_date: Optional[date] = None
    summary: str = Field(default="", max_length=2000)
    content: str = Field(default="", max_length=20000)
    linked_controls: List[str] = Field(default_factory=list)


class PolicyUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    category: Optional[str] = Field(default=None, min_length=2, max_length=100)
    version: Optional[str] = Field(default=None, max_length=30)
    status: Optional[PolicyStatusType] = None
    owner_user_id: Optional[int] = None
    approver_user_id: Optional[int] = None
    effective_date: Optional[date] = None
    next_review_date: Optional[date] = None
    summary: Optional[str] = Field(default=None, max_length=2000)
    content: Optional[str] = Field(default=None, max_length=20000)
    linked_controls: Optional[List[str]] = None


# --- V3 Schemas ---

class AuditChecklistEntry(BaseModel):
    clause_or_control: str = Field(..., min_length=1, max_length=30)
    question: str = Field(..., min_length=2, max_length=500)
    result: Literal["conforming", "nonconforming", "observation", "pending"] = "pending"
    notes: str = Field(default="", max_length=1000)


class InternalAuditCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    scope: str = Field(default="", max_length=3000)
    criteria: str = Field(default="ISO/IEC 27001:2022 Clauses 4-10 & Annex A", max_length=255)
    lead_auditor_id: Optional[int] = None
    scheduled_date: Optional[date] = None
    status: Literal["planned", "in_progress", "completed"] = "planned"
    checklist_items: List[AuditChecklistEntry] = Field(default_factory=list)
    findings_summary: str = Field(default="", max_length=5000)


class InternalAuditUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    scope: Optional[str] = Field(default=None, max_length=3000)
    criteria: Optional[str] = Field(default=None, max_length=255)
    lead_auditor_id: Optional[int] = None
    scheduled_date: Optional[date] = None
    status: Optional[Literal["planned", "in_progress", "completed"]] = None
    checklist_items: Optional[List[AuditChecklistEntry]] = None
    findings_summary: Optional[str] = Field(default=None, max_length=5000)


class NonconformityCreate(BaseModel):
    audit_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=255)
    severity: Literal["major", "minor", "observation"] = "minor"
    clause_or_control_code: str = Field(default="", max_length=30)
    description: str = Field(..., min_length=3, max_length=4000)
    root_cause: str = Field(default="", max_length=3000)
    containment_notes: str = Field(default="", max_length=3000)
    owner_user_id: Optional[int] = None
    due_date: Optional[date] = None


class NonconformityUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    severity: Optional[Literal["major", "minor", "observation"]] = None
    clause_or_control_code: Optional[str] = Field(default=None, max_length=30)
    description: Optional[str] = Field(default=None, max_length=4000)
    root_cause: Optional[str] = Field(default=None, max_length=3000)
    containment_notes: Optional[str] = Field(default=None, max_length=3000)
    owner_user_id: Optional[int] = None
    due_date: Optional[date] = None
    status: Optional[Literal["open", "in_progress", "pending_verification", "closed"]] = None


class CorrectiveActionCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    action_plan: str = Field(default="", max_length=4000)
    root_cause_notes: str = Field(..., min_length=3, max_length=3000)
    owner_user_id: Optional[int] = None
    due_date: Optional[date] = None


class CorrectiveActionUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    action_plan: Optional[str] = Field(default=None, max_length=4000)
    root_cause_notes: Optional[str] = Field(default=None, max_length=3000)
    owner_user_id: Optional[int] = None
    due_date: Optional[date] = None
    status: Optional[Literal["open", "in_progress", "implemented", "verified_closed"]] = None
    effectiveness_check_notes: Optional[str] = Field(default=None, max_length=3000)
    effectiveness_verified: Optional[bool] = None
