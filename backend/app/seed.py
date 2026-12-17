from datetime import date, timedelta
import secrets
from sqlalchemy.orm import Session
from .auth import hash_password
from .config import get_settings
from .iso27001_data import ANNEX_A_CONTROLS, CLAUSES, EDITION
from .models import (
    AssessmentItem,
    CorrectiveAction,
    EvidenceItem,
    EvidenceMapping,
    EvidenceVersion,
    InternalAudit,
    Nonconformity,
    Organization,
    PolicyDocument,
    RiskItem,
    RiskTreatmentAction,
    StandardItem,
    User,
)
from .storage import save_uploaded_bytes


def ensure_standard_catalog(db: Session):
    existing_codes = {row[0] for row in db.query(StandardItem.code).all()}
    sort_idx = 1

    for code, theme, title, summary, objective, guidance, evidence in CLAUSES:
        if code not in existing_codes:
            db.add(
                StandardItem(
                    code=code,
                    edition=EDITION,
                    item_type="clause",
                    theme=theme,
                    title=title,
                    summary=summary,
                    objective=objective,
                    guidance=guidance,
                    evidence_suggestions=evidence,
                    sort_order=sort_idx,
                )
            )
        sort_idx += 1

    for code, theme, title, summary, objective, guidance, evidence in ANNEX_A_CONTROLS:
        if code not in existing_codes:
            db.add(
                StandardItem(
                    code=code,
                    edition=EDITION,
                    item_type="control",
                    theme=theme,
                    title=title,
                    summary=summary,
                    objective=objective,
                    guidance=guidance,
                    evidence_suggestions=evidence,
                    sort_order=sort_idx,
                )
            )
        sort_idx += 1

    db.commit()


def ensure_org_assessments(db: Session, org_id: int, default_owner_id: int | None = None):
    std_items = db.query(StandardItem).order_by(StandardItem.sort_order.asc()).all()
    existing = {
        row[0]
        for row in db.query(AssessmentItem.standard_item_id)
        .filter(AssessmentItem.organization_id == org_id)
        .all()
    }
    created = []
    for item in std_items:
        if item.id not in existing:
            rec = AssessmentItem(
                organization_id=org_id,
                standard_item_id=item.id,
                applicability="applicable",
                status="not_yet_assessed",
                rationale="",
                implementation_notes="",
                reviewer_comments="",
                owner_user_id=default_owner_id,
            )
            db.add(rec)
            created.append(rec)
    db.commit()
    return created


def seed_initial_data(db: Session, demo_password: str | None = None):
    """Load ISO/IEC 27001:2022 standard catalog; optionally load fictional demo tenants in dev/test only."""
    ensure_standard_catalog(db)

    cfg = get_settings()
    if demo_password is None or cfg.environment == "production":
        return

    if db.query(Organization).count() == 0:
        org1 = Organization(
            name="Acme Cloud Solutions Pvt. Ltd.",
            industry="B2B SaaS & Cloud Infrastructure",
            size="120 employees",
            country="India",
            website="https://acmecloud.example.com",
            standard_edition=EDITION,
            scope_statement=(
                "Design, engineering, cloud hosting, and customer support of the Acme SaaS "
                "analytics platform hosted on AWS Mumbai & Frankfurt regions, including corporate IT and HR operations."
            ),
            scope_boundaries=(
                "Included: Engineering, Cloud Ops, Security, Customer Success, Corporate HQ. "
                "Excluded: Standalone marketing microsites storing no customer data."
            ),
            business_units=[
                {"name": "Platform Engineering", "lead": "Priya Nair", "description": "Core SaaS product development and CI/CD"},
                {"name": "Cloud Operations & SRE", "lead": "Rohan Mehta", "description": "Production AWS workloads and reliability"},
                {"name": "Corporate IT & People Ops", "lead": "Ananya Iyer", "description": "Endpoints, identity, onboarding, physical office"},
            ],
            locations=[
                {"name": "Bengaluru HQ", "address": "14th Main, Indiranagar, Bengaluru", "type": "Headquarters"},
                {"name": "AWS ap-south-1 / eu-central-1", "address": "Managed Cloud Regions", "type": "Cloud Infrastructure"},
            ],
            interested_parties=[
                {"party": "Enterprise SaaS Customers", "category": "Customer", "requirements": "SOC 2 / ISO 27001 alignment, encryption, 99.9% uptime, 24h breach notice"},
                {"party": "Data Protection Regulators", "category": "Regulator", "requirements": "DPDP Act & GDPR privacy safeguards, breach reporting"},
                {"party": "Employees & Contractors", "category": "Internal", "requirements": "Clear security policies, endpoint guidance, safe reporting channel"},
            ],
            key_contacts=[
                {"name": "Adit Sharma", "role": "ISMS Lead / Administrator", "email": "admin@acme-grc.demo", "phone": "+91-80-4000-1001"},
                {"name": "Meera Kapoor", "role": "Compliance Manager", "email": "compliance@acme-grc.demo", "phone": "+91-80-4000-1002"},
                {"name": "Vikram Desai", "role": "Control Owner (Engineering)", "email": "owner@acme-grc.demo", "phone": "+91-80-4000-1003"},
            ],
        )
        org2 = Organization(
            name="Northstar FinTech Ltd.",
            industry="Financial Services",
            size="250 employees",
            country="United Kingdom",
            website="https://northstar.example.com",
            standard_edition=EDITION,
            scope_statement="Payment gateway APIs, settlement ledger services, and London corporate operations.",
            scope_boundaries="London HQ and EU cloud production clusters.",
            business_units=[{"name": "Payments Core", "lead": "Sarah Jenkins", "description": "Payment processing APIs"}],
            locations=[{"name": "London Office", "address": "22 Bishopsgate, London", "type": "Headquarters"}],
            interested_parties=[{"party": "FCA / Financial Partners", "category": "Regulator", "requirements": "Operational resilience and strict access controls"}],
            key_contacts=[{"name": "Oliver Grant", "role": "CISO", "email": "admin@northstar-grc.demo", "phone": "+44-20-7946-0192"}],
        )
        db.add_all([org1, org2])
        db.commit()
        db.refresh(org1)
        db.refresh(org2)

        effective_pw = demo_password or secrets.token_urlsafe(24)
        demo_pw_hash = hash_password(effective_pw)

        users_org1 = [
            User(organization_id=org1.id, email="admin@acme-grc.demo", full_name="Adit Sharma", role="administrator", password_hash=demo_pw_hash),
            User(organization_id=org1.id, email="compliance@acme-grc.demo", full_name="Meera Kapoor", role="compliance_manager", password_hash=demo_pw_hash),
            User(organization_id=org1.id, email="owner@acme-grc.demo", full_name="Vikram Desai", role="control_owner", password_hash=demo_pw_hash),
            User(organization_id=org1.id, email="auditor@acme-grc.demo", full_name="Elena Rostova", role="auditor", password_hash=demo_pw_hash),
            User(organization_id=org1.id, email="management@acme-grc.demo", full_name="Rajesh Verma", role="management", password_hash=demo_pw_hash),
        ]
        user_org2 = User(
            organization_id=org2.id,
            email="admin@northstar-grc.demo",
            full_name="Oliver Grant",
            role="administrator",
            password_hash=demo_pw_hash,
        )
        db.add_all(users_org1 + [user_org2])
        db.commit()

        owner_user = next(u for u in users_org1 if u.role == "control_owner")
        compliance_user = next(u for u in users_org1 if u.role == "compliance_manager")
        auditor_user = next(u for u in users_org1 if u.role == "auditor")

        ensure_org_assessments(db, org1.id, default_owner_id=owner_user.id)
        ensure_org_assessments(db, org2.id, default_owner_id=user_org2.id)

        sample_statuses = {
            "4.1": ("compliant", "applicable", "", "Annual SWOT/PESTLE review completed in Q1.", "Verified against Q1 board pack."),
            "4.2": ("compliant", "applicable", "", "Interested party register documented in onboarding workspace.", ""),
            "4.3": ("compliant", "applicable", "", "ISMS scope signed off by executive leadership.", ""),
            "5.1": ("compliant", "applicable", "", "CEO & CTO approved ISMS charter and budget.", ""),
            "5.2": ("partially_compliant", "applicable", "", "Policy drafted; awaiting annual acknowledgement from 12 new hires.", "Track remaining acknowledgements."),
            "6.1.2": ("partially_compliant", "applicable", "", "Methodology defined; annual risk register review underway.", ""),
            "A.5.1": ("compliant", "applicable", "", "Information Security Policy v2.1 published internally.", "Checked version header and sign-off."),
            "A.5.15": ("compliant", "applicable", "", "RBAC enforced across AWS, GitHub, and Okta.", ""),
            "A.5.23": ("partially_compliant", "applicable", "", "AWS hardening baseline active; SaaS vendor matrix needs update.", ""),
            "A.6.3": ("partially_compliant", "applicable", "", "88% annual security awareness completion.", "Follow up with 14 overdue staff."),
            "A.7.1": ("compliant", "applicable", "", "Bengaluru HQ uses badge-controlled reception and server closet.", ""),
            "A.7.11": ("not_applicable", "excluded", "No on-premises data centre; production workloads run exclusively in managed AWS cloud regions.", "Verified AWS shared responsibility.", "Valid exclusion for cloud-native scope."),
            "A.8.5": ("compliant", "applicable", "", "Hardware/TOTP MFA enforced for 100% of SSO and AWS accounts.", ""),
            "A.8.8": ("non_compliant", "applicable", "", "Container CVE remediation SLA exceeded on 3 staging images.", "Requires corrective action and SLA enforcement."),
            "A.8.13": ("compliant", "applicable", "", "Automated encrypted daily RDS and S3 backups with quarterly restore tests.", ""),
            "A.8.15": ("partially_compliant", "applicable", "", "Centralized CloudTrail active; application audit logging rollout 70% complete.", ""),
        }
        items = (
            db.query(AssessmentItem)
            .join(StandardItem)
            .filter(AssessmentItem.organization_id == org1.id)
            .all()
        )
        for rec in items:
            code = rec.standard_item.code
            if code in sample_statuses:
                st, app, rat, notes, rev = sample_statuses[code]
                rec.status = st
                rec.applicability = app
                rec.rationale = rat
                rec.implementation_notes = notes
                rec.reviewer_comments = rev
                rec.updated_by_id = compliance_user.id
        db.commit()

        seed_v2_demo_data(db, org1.id, compliance_user.id, owner_user.id)
        seed_v3_demo_data(db, org1.id, compliance_user.id, owner_user.id, auditor_user.id)
    else:
        for org in db.query(Organization).all():
            ensure_org_assessments(db, org.id)


def seed_v2_demo_data(db: Session, org_id: int, compliance_id: int, owner_id: int):
    if db.query(RiskItem).filter(RiskItem.organization_id == org_id).count() == 0:
        r1 = RiskItem(
            organization_id=org_id,
            risk_code="RSK-001",
            title="Unpatched container base images in production cluster",
            asset="Production EKS / Container Registry",
            threat="Exploitation of known CVEs in OS or runtime packages",
            vulnerability="Manual container rebuild cadence without automated SLA gates",
            likelihood=4,
            impact=4,
            risk_score=16,
            risk_rating="High",
            risk_owner_id=owner_id,
            treatment_decision="mitigate",
            status="in_treatment",
            linked_control_codes=["A.8.8", "A.8.29", "A.8.32"],
            created_by_id=compliance_id,
        )
        r2 = RiskItem(
            organization_id=org_id,
            risk_code="RSK-002",
            title="Phishing compromise of employee SSO credentials",
            asset="Corporate Identity Provider (Okta / Workspace)",
            threat="Targeted credential harvesting & session hijacking",
            vulnerability="New contractors awaiting phishing-resistant MFA onboarding",
            likelihood=3,
            impact=4,
            risk_score=12,
            risk_rating="High",
            risk_owner_id=owner_id,
            treatment_decision="mitigate",
            status="in_treatment",
            linked_control_codes=["A.5.17", "A.6.3", "A.8.5"],
            created_by_id=compliance_id,
        )
        r3 = RiskItem(
            organization_id=org_id,
            risk_code="RSK-003",
            title="Delayed third-party SaaS sub-processor security review",
            asset="Customer Analytics Data Pipeline",
            threat="Vendor data exposure or non-compliant sub-processor change",
            vulnerability="Annual vendor reassessment schedule tracked in spreadsheets",
            likelihood=2,
            impact=4,
            risk_score=8,
            risk_rating="Medium",
            risk_owner_id=compliance_id,
            treatment_decision="mitigate",
            status="open",
            linked_control_codes=["A.5.19", "A.5.21", "A.5.22"],
            created_by_id=compliance_id,
        )
        db.add_all([r1, r2, r3])
        db.flush()

        t1 = RiskTreatmentAction(
            organization_id=org_id,
            risk_id=r1.id,
            title="Enforce CI/CD vulnerability gate blocking Critical/High CVEs > 7 days",
            description="Integrate Trivy scanner in GitHub Actions with automated Slack alerts and 7-day SLA.",
            selected_controls=["A.8.8", "A.8.29"],
            owner_user_id=owner_id,
            target_date=date.today() + timedelta(days=21),
            progress_pct=65,
            status="in_progress",
        )
        t2 = RiskTreatmentAction(
            organization_id=org_id,
            risk_id=r2.id,
            title="Require FIDO2/TOTP enrollment before initial SSO login",
            description="Apply mandatory MFA enrollment rule across all contractor groups.",
            selected_controls=["A.5.17", "A.8.5"],
            owner_user_id=owner_id,
            target_date=date.today() + timedelta(days=10),
            progress_pct=90,
            status="in_progress",
        )
        db.add_all([t1, t2])

    if db.query(PolicyDocument).filter(PolicyDocument.organization_id == org_id).count() == 0:
        policies = [
            PolicyDocument(
                organization_id=org_id,
                title="Information Security Policy",
                category="Information Security Policy",
                version="2.1",
                status="approved",
                owner_user_id=compliance_id,
                approver_user_id=compliance_id,
                effective_date=date.today() - timedelta(days=90),
                next_review_date=date.today() + timedelta(days=275),
                summary="Top-level ISMS mandate establishing management commitment, security principles, and governance.",
                content="1. Purpose\nDefine Acme Cloud Solutions' commitment to protecting confidentiality, integrity, and availability.\n\n2. Scope\nApplies to all employees, contractors, and systems within the ISMS scope.\n\n3. Governance\nReviewed annually by Compliance and approved by Executive Management.",
                linked_controls=["5.2", "A.5.1"],
            ),
            PolicyDocument(
                organization_id=org_id,
                title="Access Control & Identity Standard",
                category="Access Control",
                version="1.4",
                status="approved",
                owner_user_id=owner_id,
                approver_user_id=compliance_id,
                effective_date=date.today() - timedelta(days=60),
                next_review_date=date.today() + timedelta(days=305),
                summary="Least-privilege RBAC, SSO/MFA enforcement, and quarterly access recertification rules.",
                content="All production and corporate applications require SSO with MFA. Privileged access is time-bounded and reviewed quarterly.",
                linked_controls=["A.5.15", "A.5.16", "A.5.18", "A.8.2", "A.8.5"],
            ),
            PolicyDocument(
                organization_id=org_id,
                title="Incident Response & Escalation Playbook",
                category="Incident Response",
                version="1.2",
                status="in_review",
                owner_user_id=owner_id,
                effective_date=date.today() - timedelta(days=30),
                next_review_date=date.today() + timedelta(days=180),
                summary="Triage, containment, forensic evidence preservation, and 24-72h notification procedures.",
                content="Covers Severity 1-4 classification, containment runbooks, regulator notification timelines, and post-incident reviews.",
                linked_controls=["A.5.24", "A.5.25", "A.5.26", "A.5.27", "A.5.28"],
            ),
            PolicyDocument(
                organization_id=org_id,
                title="Backup, Encryption & Disaster Recovery Procedure",
                category="Backup & Recovery",
                version="2.0",
                status="approved",
                owner_user_id=owner_id,
                approver_user_id=compliance_id,
                effective_date=date.today() - timedelta(days=45),
                next_review_date=date.today() + timedelta(days=320),
                summary="Automated encrypted daily backups, immutable retention, RTO/RPO targets, and quarterly restore testing.",
                content="Production databases undergo daily encrypted snapshots replicated cross-region with quarterly restore verification.",
                linked_controls=["A.5.29", "A.5.30", "A.8.13", "A.8.24"],
            ),
        ]
        db.add_all(policies)

    db.commit()

    if db.query(EvidenceItem).filter(EvidenceItem.organization_id == org_id).count() == 0:
        a85 = (
            db.query(AssessmentItem)
            .join(StandardItem, AssessmentItem.standard_item_id == StandardItem.id)
            .filter(AssessmentItem.organization_id == org_id, StandardItem.code == "A.8.5")
            .first()
        )
        ev = EvidenceItem(
            organization_id=org_id,
            title="Okta SSO & Hardware MFA Policy Export",
            description="Exported IdP authentication policy confirming 100% MFA enforcement.",
            collection_date=date.today() - timedelta(days=10),
            review_status="approved",
            reviewer_user_id=compliance_id,
            created_by_id=owner_id,
        )
        db.add(ev)
        db.flush()
        if a85:
            db.add(EvidenceMapping(evidence_id=ev.id, assessment_item_id=a85.id))
        m1 = save_uploaded_bytes(org_id, "okta_mfa_policy_v1.txt", b"Okta MFA policy v1 - Corporate SSO", encrypt=True)
        m2 = save_uploaded_bytes(org_id, "okta_mfa_policy_v2.txt", b"Okta MFA policy v2 - Added AWS IAM Identity Center", encrypt=True)
        db.add_all([
            EvidenceVersion(
                evidence_id=ev.id,
                version_number=1,
                original_filename=m1["original_filename"],
                stored_filename=m1["stored_filename"],
                content_type="text/plain",
                file_size=m1["file_size"],
                sha256_hash=m1["sha256_hash"],
                is_encrypted=m1["is_encrypted"],
                version_notes="Initial Q3 baseline capture",
                uploaded_by_id=owner_id,
            ),
            EvidenceVersion(
                evidence_id=ev.id,
                version_number=2,
                original_filename=m2["original_filename"],
                stored_filename=m2["stored_filename"],
                content_type="text/plain",
                file_size=m2["file_size"],
                sha256_hash=m2["sha256_hash"],
                is_encrypted=m2["is_encrypted"],
                version_notes="Updated with AWS Identity Center enforcement",
                uploaded_by_id=owner_id,
            ),
        ])
        db.commit()


def seed_v3_demo_data(db: Session, org_id: int, compliance_id: int, owner_id: int, auditor_id: int):
    if db.query(InternalAudit).filter(InternalAudit.organization_id == org_id).count() == 0:
        audit = InternalAudit(
            organization_id=org_id,
            audit_code="AUD-2026-01",
            title="Q4 2026 Pre-Certification Internal ISMS Audit",
            scope="Platform Engineering, Cloud Ops (AWS ap-south-1), Corporate IT",
            criteria="ISO/IEC 27001:2022 Clauses 4-10 & Annex A",
            lead_auditor_id=auditor_id,
            scheduled_date=date.today() - timedelta(days=14),
            status="in_progress",
            checklist_items=[
                {"clause_or_control": "A.8.5", "question": "Is MFA enforced across all production and SSO logins?", "result": "conforming", "notes": "Okta & AWS IAM verified."},
                {"clause_or_control": "A.8.8", "question": "Are container CVEs patched within defined SLA?", "result": "nonconforming", "notes": "3 staging images exceeded 14-day SLA."},
                {"clause_or_control": "A.6.3", "question": "Have all staff completed annual security awareness training?", "result": "observation", "notes": "14 new hires pending completion."},
            ],
            findings_summary="Strong identity/MFA and backup posture; minor gap in container vulnerability SLA enforcement.",
        )
        db.add(audit)
        db.flush()

        nc = Nonconformity(
            organization_id=org_id,
            audit_id=audit.id,
            nc_code="NC-001",
            title="Staging container images exceeded 14-day High CVE patching SLA",
            severity="minor",
            clause_or_control_code="A.8.8",
            description="Three container images in staging carried unpatched OpenSSL CVEs beyond the 14-day threshold.",
            root_cause="Weekly base-image rebuild cron failed silently on staging ECR repository.",
            containment_notes="Triggered manual rebuild and patched staging pods.",
            owner_user_id=owner_id,
            due_date=date.today() - timedelta(days=2),
            status="in_progress",
            created_by_id=auditor_id,
        )
        db.add(nc)
        db.flush()

        ca = CorrectiveAction(
            organization_id=org_id,
            nonconformity_id=nc.id,
            title="Add automated CI/CD CVE failure alert & nightly base-image rebuild",
            action_plan="Configure GitHub Actions nightly rebuild + PagerDuty alert on scanner failure.",
            root_cause_notes="Silent cron failure without alerting allowed stale base images to persist.",
            owner_user_id=owner_id,
            due_date=date.today() - timedelta(days=1),
            status="in_progress",
        )
        db.add(ca)
        db.commit()
