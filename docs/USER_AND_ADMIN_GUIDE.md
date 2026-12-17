# User & Administrator Guide

## Roles & Capabilities
1. **Administrator**: Configures organisation onboarding, manages user accounts and roles (`/users`), inspects full audit logs (`/audit-logs`), and oversees all ISMS modules.
2. **Compliance Manager**: Drives onboarding, clause/control assessments, risk assessments, residual-risk approvals, Statement of Applicability exclusions/justifications, policy approvals, and report exports.
3. **Control Owner**: Updates implementation status and notes on controls, uploads encrypted evidence versions, executes risk treatment actions, and records corrective action plans.
4. **Auditor**: Reviews assessments (adds reviewer comments), plans internal audits, raises nonconformities, verifies corrective action effectiveness before closure, and exports audit reports.
5. **Management (Read-Only)**: Views the live readiness dashboard, overdue action tracker, registers, and downloads management review PDF/Excel packs; all write operations are blocked on the server.

## Operational Workflow
1. **Sign In** at `http://localhost:5173` using any demo role or created user.
2. **Organisation Onboarding**: Confirm company profile, ISMS scope statement, business units, locations, interested parties, and contacts.
3. **Assess Clauses 4–10 & Annex A Controls**: Review plain-language summaries and guidance, assign owners, and set statuses. Marking an item `Not Applicable` requires a written rationale.
4. **Evidence Upload**: Attach files mapped to clauses/controls. Files are encrypted with Fernet AES before disk storage. Uploading with the same title or via "Upload New Version" preserves all prior versions.
5. **Risk & Treatment**: Add risks (score `Likelihood × Impact` is calculated automatically), assign treatment actions, and record formal residual-risk acceptance.
6. **Statement of Applicability (SoA)**: Review all 93 Annex A controls, verify inclusion/exclusion justifications, and monitor evidence coverage.
7. **Internal Audit & CAPA**: Plan audits, log nonconformities, record root causes, verify corrective action effectiveness (Auditor/Admin), and close findings.
8. **Dashboard & Reports**: Monitor live readiness %, overdue items, and export PDF/Excel packs.
