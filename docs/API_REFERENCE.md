# API Reference

Interactive OpenAPI documentation is automatically served by FastAPI at `http://127.0.0.1:8000/docs`.

| Group | Method & Path | Purpose | Required Permission |
| :--- | :--- | :--- | :--- |
| Health | `GET /api/health` | Service status, edition & disclaimer | Public |
| Auth | `POST /api/auth/login` | Authenticate & obtain JWT | Public |
| Auth | `GET /api/auth/me` | Current user profile & permissions | Authenticated |
| Auth | `GET /api/auth/users` / `POST /api/auth/users` | List or create tenant users | `users:manage` |
| Onboarding | `GET /api/organization` | Get tenant profile & scope | `org:read` |
| Onboarding | `PUT /api/organization` | Update profile, units, locations, scope | `org:write` |
| Checklist | `GET /api/checklist` | List Clauses 4-10 & 93 Annex A controls | `checklist:read` |
| Checklist | `GET /api/checklist/{id}` | Single item (tenant-isolated) | `checklist:read` |
| Checklist | `PATCH /api/checklist/{id}` | Update status/notes/rationale/comments | `checklist:write` or `checklist:comment` |
| Evidence | `GET /api/evidence` / `GET /api/evidence/{id}` | List or inspect evidence & versions | `evidence:read` |
| Evidence | `POST /api/evidence` | Upload encrypted evidence (auto-versions same title) | `evidence:write` |
| Evidence | `POST /api/evidence/{id}/versions` | Append new version without overwriting | `evidence:write` |
| Evidence | `GET /api/evidence/{id}/versions/{vid}/download` | Decrypt & download historical version | `evidence:read` |
| Risks | `GET /api/risks` / `GET /api/risks/{id}` | List or inspect risk register + formula | `risk:read` |
| Risks | `POST /api/risks` / `PATCH /api/risks/{id}` | Create/update risk (server-computed score) | `risk:write` |
| Risks | `POST /api/risks/{id}/treatments` | Add risk treatment action | `risk:write` or `risk:update_treatment` |
| Risks | `POST /api/risks/{id}/accept-residual` | Approve residual risk with rationale | `risk:approve_residual` |
| SoA | `GET /api/soa` / `PATCH /api/soa/{id}` | View & update Statement of Applicability | `soa:read` / `soa:write` |
| Policies | `GET /api/policies` / `GET /api/policies/{id}` | List or read policies | `policy:read` |
| Policies | `POST /api/policies` / `PATCH /api/policies/{id}` | Create or approve policy | `policy:write` |
| Audits | `GET /api/audits` / `POST /api/audits` | Internal audit programme | `audit:read` / `audit:write` |
| CAPA | `POST /api/audits/nonconformities` | Raise nonconformity | `audit:write` |
| CAPA | `PATCH /api/audits/nonconformities/{id}` | Update/close NC (requires root cause + verified CA) | `audit:write` + `audit:verify` |
| CAPA | `POST /api/audits/nonconformities/{id}/actions` | Create corrective action | `audit:write` or `checklist:write` |
| CAPA | `PATCH /api/audits/actions/{id}` | Update or verify effectiveness | `audit:verify` to close |
| Dashboard | `GET /api/dashboard` | Live readiness %, risk dist, overdue items | `reports:read` |
| Reports | `GET /api/reports/export?report_type=...&format=pdf\|xlsx` | Export 6 report types in PDF or Excel | `reports:export` |
| Audit Log | `GET /api/audit-logs` | View immutable who/what/when change trail | `audit_logs:read` |
