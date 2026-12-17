# Demo Scenario, Final Report & Presentation Outline

## 5-Minute Live Demo Scenario
1. **Login & RBAC (`G-01`, `G-13`)**: Start at Login (`http://localhost:5173`), inspect the 5 demo roles, sign in as **Management (Read-Only)** to show read-only executive view, then sign in as **Compliance Manager**.
2. **Onboarding & Scope (`G-02`)**: Open **Organisation Onboarding**, view Acme Cloud Solutions' ISMS scope, business units, locations, and interested parties.
3. **Clauses 4–10 & 93 Annex A Controls (`G-03`, `G-04`)**: Open **Assess Clauses & Controls**, highlight theme counts (`37 + 8 + 14 + 34 = 93`) and plain-language summaries, and demonstrate rationale enforcement when choosing `Not Applicable`.
4. **Evidence Versioning & Encryption (`G-05`, `G-16`)**: Open **Evidence Repository**, view `Okta SSO & Hardware MFA Policy Export` (`v1`, `v2`), and upload a new version without overwriting history.
5. **Risk Register, Treatment & Residual Acceptance (`G-06`, `G-08`)**: Open **Risk Register**, create a `4 × 5 = 20 (High)` risk, add a treatment action, and approve residual risk.
6. **Statement of Applicability & Policies (`G-07`)**: Show live-synced **SoA** with exclusion justifications and the **Policy Repository**.
7. **Internal Audit, CAPA Closure Gate & Overdue Tracking (`G-09`, `G-11`)**: Open **Audits & CAPA**, show overdue `NC-001`, demonstrate that closing an NC requires root cause and effectiveness verification by an Auditor.
8. **Live Dashboard, Exports & Audit Log (`G-10`, `G-12`, `G-14`, `G-16`)**: Show live readiness %, download Gap Assessment & SoA PDF/Excel reports, and open **Audit Log** to inspect recorded who/what/when history.

## Final Project Summary & Presentation Outline
- **Slide 1**: Problem Statement — Spreadsheet-driven ISO 27001 compliance causes fragmented evidence, stale SoAs, and weak audit traceability.
- **Slide 2**: Solution Overview — End-to-end GRC workspace linking Clauses 4–10, 93 Annex A controls, risks, treatments, policies, evidence, and audits.
- **Slide 3**: System Architecture & Data Model — React + FastAPI + SQLAlchemy (SQLite demo / PostgreSQL-ready) + Fernet encrypted storage.
- **Slide 4**: Security & Governance Design — 5-role RBAC enforced server-side, multi-tenant isolation, bcrypt passwords, immutable audit log, non-certification disclaimer.
- **Slide 5**: Incremental Delivery & Verification — V1 through V4 validated against 16 acceptance tests (`G-01`–`G-16`).
- **Slide 6**: Future Enhancements — Automated reminder emails, multi-framework crosswalks (NIST CSF / SOC 2), and optional AI evidence assistant with human review.
