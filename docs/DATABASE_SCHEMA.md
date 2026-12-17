# Database Schema & PostgreSQL Readiness

## Entity-Relationship Diagram
```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : employs
    ORGANIZATIONS ||--o{ ASSESSMENT_ITEMS : tracks
    STANDARD_ITEMS ||--o{ ASSESSMENT_ITEMS : defines
    ORGANIZATIONS ||--o{ EVIDENCE_ITEMS : owns
    EVIDENCE_ITEMS ||--o{ EVIDENCE_VERSIONS : versions
    EVIDENCE_ITEMS ||--o{ EVIDENCE_MAPPINGS : maps
    ASSESSMENT_ITEMS ||--o{ EVIDENCE_MAPPINGS : linked_to
    ORGANIZATIONS ||--o{ RISK_ITEMS : manages
    RISK_ITEMS ||--o{ RISK_TREATMENT_ACTIONS : mitigates
    ORGANIZATIONS ||--o{ POLICY_DOCUMENTS : stores
    ORGANIZATIONS ||--o{ INTERNAL_AUDITS : conducts
    INTERNAL_AUDITS ||--o{ NONCONFORMITIES : raises
    NONCONFORMITIES ||--o{ CORRECTIVE_ACTIONS : remediates
    ORGANIZATIONS ||--o{ AUDIT_LOGS : records
```

## Tables Summary
1. `organizations`: Tenant root holding company profile, `standard_edition` (`ISO/IEC 27001:2022`), ISMS scope statement, boundaries, business units, locations, interested parties, and key contacts.
2. `users`: Tenant-scoped users with `role` (`administrator`, `compliance_manager`, `control_owner`, `auditor`, `management`) and `bcrypt` `password_hash`.
3. `standard_items`: Original plain-language catalog of 30 Clauses (4.1–10.2) and 93 Annex A controls (37 Organisational, 8 People, 14 Physical, 34 Technological).
4. `assessment_items`: Per-organisation assessment status (`compliant`, `partially_compliant`, `non_compliant`, `not_applicable`, `not_yet_assessed`), applicability, rationale, implementation notes, reviewer comments, and owner.
5. `evidence_items`, `evidence_mappings`, `evidence_versions`: Multi-control evidence mapping with immutable append-only version history, SHA-256 digests, and encrypted storage flags.
6. `risk_items` & `risk_treatment_actions`: Asset/threat/vulnerability register, server-computed `likelihood * impact` score & rating, treatment actions, and residual-risk approver sign-off.
7. `policy_documents`: Versioned policy repository linked to controls and review dates.
8. `internal_audits`, `nonconformities`, `corrective_actions`: Audit programme, findings, root-cause tracking, due dates, and effectiveness verification gate.
9. `audit_logs`: Immutable who/what/when/old->new traceability log.

## PostgreSQL Migration Notes
`backend/app/database.py` reads `DATABASE_URL` from the environment and avoids SQLite-specific column types (`JSON` and standard SQL types are used throughout). Setting `DATABASE_URL=postgresql+psycopg2://...` runs seamlessly against PostgreSQL.
