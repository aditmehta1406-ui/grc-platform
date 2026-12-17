# Test Cases & Verified Results (G-01 to G-16)

All 16 acceptance tests were executed via automated `pytest` integration suites (`backend/tests/test_v1.py` – `test_v4.py`) against the FastAPI application and SQLite database.

| ID | Requirement Test | Verification Method | Result |
| :--- | :--- | :--- | :--- |
| **G-01** | Login and 5 roles | Logged in all 5 demo roles; verified distinct permission sets & role claims | **PASS** |
| **G-02** | Onboarding saves | Updated company name, scope, and business unit via `PUT /api/organization` and refetched | **PASS** |
| **G-03** | Clauses 4–10 and 93 controls | Verified 37 Organisational + 8 People + 14 Physical + 34 Technological = 93 controls and Clauses 4–10, edition `ISO/IEC 27001:2022` | **PASS** |
| **G-04** | 5 statuses with rationale | Marked control `not_applicable` with blank rationale -> HTTP 422 refused; with rationale -> saved | **PASS** |
| **G-05** | Evidence versions | Uploaded same evidence title twice; verified v1 and v2 both preserved, mapped to `A.8.5`, and downloadable | **PASS** |
| **G-06** | Risk rating | Created risk with Likelihood=4, Impact=5 -> server computed score `20` and rating `High` | **PASS** |
| **G-07** | SoA builder | Excluded `A.7.12` with justification (blank refused 422); SoA reflected exclusion and rationale | **PASS** |
| **G-08** | Treatment plan & residual risk | Added treatment action (owner, target date, progress 100%) and accepted residual risk (`Low`, approver & timestamp saved) | **PASS** |
| **G-09** | Audit and corrective action | Raised NC; closing directly refused (422); required root cause + CA + effectiveness verification before closing | **PASS** |
| **G-10** | Dashboard is live | Marked `not_yet_assessed` item `compliant`; confirmed dashboard `readiness_pct` increased immediately | **PASS** |
| **G-11** | Overdue tracking | Created NC with past due date; verified `is_overdue=True` and presence in dashboard `overdue_items` | **PASS** |
| **G-12** | Reports export | Downloaded all 6 reports (`gap_assessment`, `soa`, `risk_register`, `evidence_index`, `audit_report`, `management_review`) in PDF (`%PDF`) and Excel (`.xlsx`) | **PASS** |
| **G-13** | Server-side permissions | Attempted writes across all endpoints as `management` -> HTTP 403 Forbidden | **PASS** |
| **G-14** | Audit log | Changed risk `treatment_decision`; verified `audit_logs` recorded actor email, timestamp, old value, and new value | **PASS** |
| **G-15** | Tenant isolation | Attempted reading/updating Acme Org 1 records by ID using Northstar Org 2 token -> HTTP 403 Access Denied | **PASS** |
| **G-16** | No certification claim + security | Verified dashboard & exported reports display readiness disclaimer only, bcrypt password hashes (`$2*`), and Fernet-encrypted evidence on disk | **PASS** |
