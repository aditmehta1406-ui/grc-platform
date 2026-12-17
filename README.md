# ISO/IEC 27001:2022 Compliance Checklist & Management Platform (GRC)

An end-to-end Governance, Risk, and Compliance (GRC) platform helping organisations understand, assess, implement, and continuously manage an Information Security Management System (ISMS) aligned with **ISO/IEC 27001:2022**.

> **Readiness Disclaimer:** This platform supports ISMS readiness assessment, gap analysis, and audit preparation only. Readiness scores and checklist statuses do **not** constitute formal ISO/IEC 27001 certification, which can only be granted by an accredited certification body.

---

## Problem Statement

Managing ISO/IEC 27001:2022 compliance in disconnected spreadsheets leads to fragmented evidence, out-of-date Statements of Applicability (SoA), missing risk treatment traceability, and weak audit history. Organisations need a unified workspace where every control assessment, evidence version, risk treatment, policy, audit finding, and corrective action stays linked and auditable.

---

## Product Overview

The platform provides a multi-tenant ISMS workspace with server-side 5-role RBAC (`administrator`, `compliance_manager`, `control_owner`, `auditor`, `management`), Fernet-encrypted evidence storage, immutable audit logging, and live PDF/Excel reporting.

---

## Implemented Governance, Risk & Control Features

### Governance Features
- **Organisation Onboarding:** Define ISMS scope statements, boundaries, business units, locations, interested parties, and key contacts.
- **Policy Repository (`policy_router.py`):** Track ISMS policy documents, versions, statuses (`draft`, `in_review`, `approved`, `retired`), effective dates, and review schedules.
- **Users & Role-Based Access Control (`auth_router.py`):** 5 distinct RBAC roles enforced server-side with administrator user provisioning and activation controls.
- **Immutable Audit Log (`audit_log_router.py`):** Captures `actor_email`, `actor_role`, `entity_type`, `entity_id`, `action`, `old_value`, `new_value`, and timestamps across changes.

### Risk Management Capabilities
- **Risk Register (`risk_router.py`):** Create risks with server-computed Likelihood × Impact scores and ratings (`Low`, `Medium`, `High`, `Critical`).
- **Treatment Plans & Residual Risk Acceptance:** Track treatment actions (`owner`, `target_date`, `progress_pct`), decisions (`mitigate`, `accept`, `transfer`, `avoid`), and residual risk acceptance sign-off with approver and timestamp.

### Control Assessment, Audits & Evidence Management
- **Checklist Assessments (`checklist_router.py`):** Assess ISO/IEC 27001:2022 Clauses 4–10 and all 93 Annex A controls across 5 statuses (`compliant`, `partially_compliant`, `non_compliant`, `not_applicable`, `not_yet_assessed`) with mandatory rationale when marking `not_applicable`.
- **Statement of Applicability (`soa_router.py`):** Live-synced SoA builder reflecting applicability, justification, and control statuses.
- **Encrypted Evidence Vault (`evidence_router.py`, `storage.py`):** Upload versioned evidence (`v1`, `v2`, ...) mapped to clauses/controls, SHA-256 checksummed and Fernet-encrypted at rest.
- **Internal Audits & CAPA (`audit_router.py`):** Manage audits, nonconformities (`NC`), overdue tracking, and corrective actions enforcing root cause and effectiveness verification before closure.
- **Live Dashboard & Exports (`dashboard_router.py`, `reports_router.py`):** Live readiness metrics and downloadable PDF (`reportlab`) & Excel (`.xlsx`, `openpyxl`) reports across 6 report types.

---

## Framework Coverage

- **ISO/IEC 27001:2022 (Implemented):** Clauses 4–10 plus all **93 Annex A controls** (37 Organisational, 8 People, 14 Physical, 34 Technological) stored in `backend/app/iso27001_data.py` using original plain-language summaries (without reproducing copyrighted ISO standard text).
- No other compliance frameworks (e.g., SOC 2, NIST CSF) are implemented in code yet.

---

## Architecture Overview

- **Frontend (`frontend/`):** React 19 + Vite + React Router (`App.jsx`, `AuthContext.jsx`, `Layout.jsx`, 12 feature pages).
- **Backend (`backend/app/`):** FastAPI application with modular routers, SQLAlchemy ORM (`models.py`), Pydantic schemas (`schemas.py`), PBKDF2/bcrypt auth (`auth.py`), and Fernet storage (`storage.py`).
- **Database:** SQLite (`iso27001_grc.db`, gitignored) for local use or PostgreSQL via `DATABASE_URL`.

See [docs/ARCHITECTURE_AND_DATAFLOW.md](docs/ARCHITECTURE_AND_DATAFLOW.md), [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md), and [docs/API_REFERENCE.md](docs/API_REFERENCE.md).

---

## Technology Stack

- **Frontend:** React 19.3, Vite 8, React Router DOM 7, Lucide React, oxlint
- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Pydantic, PyJWT, bcrypt, cryptography (Fernet), openpyxl, reportlab
- **Testing:** `pytest` + FastAPI `TestClient`

---

## Directory Structure

```text
ISO27001/
├── .env.example                       # Environment template (placeholders only)
├── .gitignore                         # Excludes .env, *.fernet.key, storage_files/, *.db, .venv, node_modules
├── package.json                       # Workspace helper scripts
├── README.md
├── backend/
│   ├── app/
│   │   ├── auth.py                    # bcrypt hashing, JWT, RBAC & initial admin bootstrap
│   │   ├── audit_logger.py            # Immutable audit log helper
│   │   ├── bootstrap_admin.py         # One-time CLI initial administrator creator
│   │   ├── config.py                  # Fail-closed runtime/production settings
│   │   ├── database.py                # SQLAlchemy engine & session setup
│   │   ├── iso27001_data.py           # Clauses 4-10 & 93 Annex A control catalog
│   │   ├── main.py                    # FastAPI app, CORS & startup catalog seeding
│   │   ├── models.py                  # Relational ORM models + SystemSetting
│   │   ├── rotate_key.py              # Safe Fernet key rotation CLI
│   │   ├── schemas.py                 # Pydantic schemas
│   │   ├── seed.py                    # Standard catalog & optional dev-only demo tenant seeder
│   │   ├── seed_demo.py               # Explicit CLI for fictional Acme/Northstar demo tenants
│   │   ├── storage.py                 # Safe Fernet key resolution & encrypted file storage
│   │   └── routers/                   # 11 API routers (auth, org, checklist, evidence, risk, soa, policy, audit, audit_log, dashboard, reports)
│   └── tests/                         # test_v1.py .. test_v4.py (G-01..G-16) & test_security_and_bootstrap.py
├── docs/                              # Architecture, schema, API reference, demo scenario, test results, user guide
└── frontend/
    ├── package.json
    ├── package-lock.json
    └── src/
        ├── App.jsx
        ├── api.js
        ├── context/AuthContext.jsx
        ├── components/Layout.jsx
        └── pages/                     # Login/Bootstrap, Onboarding, Dashboard, Checklist, Evidence, Risks, SoA, Policies, Audits, Reports, AuditLog, Users
```

---

## Installation Instructions

### 1. Backend Environment
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install fastapi uvicorn[standard] sqlalchemy pydantic python-multipart pyjwt bcrypt cryptography openpyxl reportlab pytest httpx
```

### 2. Frontend Dependencies
```powershell
cd frontend
npm install
```

---

## Environment Configuration

Copy `.env.example` to `.env` in the repository root (`.env` is gitignored):

```powershell
Copy-Item .env.example .env
```

- **Development (`ENVIRONMENT=development`):** Defaults to SQLite (`sqlite:///./iso27001_grc.db`) and local CORS origins. If `GRC_EVIDENCE_KEY` is unset and no encrypted files exist yet, a local `.fernet.key` is created once under `GRC_STORAGE_DIR` (gitignored) and reused thereafter.
- **Production (`ENVIRONMENT=production`):** Requires:
  - A strong 32+ character `JWT_SECRET_KEY` (development default rejected).
  - An explicit valid Fernet key in `GRC_EVIDENCE_KEY` (automatic local key generation disabled).
  - Explicit `GRC_CORS_ORIGINS` without wildcards (`*`).

---

## Evidence Encryption Key Management, Backup & Recovery

- **Never commit `backend/storage_files/.fernet.key` or `backend/storage_files/`.** Both are excluded in `.gitignore`.
- **Backup:** Copy `GRC_EVIDENCE_KEY` (or your local `backend/storage_files/.fernet.key`) to an offline password manager / KMS vault immediately after setup. Without the exact key used to encrypt `.enc` files, existing evidence cannot be decrypted.
- **Failure Safety:** If encrypted `.enc` files exist on disk and both `GRC_EVIDENCE_KEY` and `.fernet.key` are missing or invalid, the application fails safely (`EvidenceKeyError` / `HTTP 503`) rather than silently generating a mismatched key.
- **Safe Key Rotation:** To rotate an existing Fernet key without losing access to existing evidence:
  ```powershell
  .\.venv\Scripts\python.exe -m backend.app.rotate_key
  ```
  This decrypts all `.enc` files with the old key, verifies every file before writing, re-encrypts with the new key, and updates `.fernet.key` if file-backed.

---

## Database Setup, Initial Administrator Bootstrap & Demo Data

On startup, `Base.metadata.create_all` initializes tables and `ensure_standard_catalog` populates Clauses 4–10 and the 93 Annex A controls. **No default user accounts or passwords are created automatically.**

*(Optional PostgreSQL)*: Set `DATABASE_URL=postgresql+psycopg2://<user>:<password>@<host>:5432/iso27001_grc`.

### Creating Your First Administrator
Use **one** of these one-time methods (each refuses to run once an administrator exists):
1. **First-Run Web UI:** Open `http://localhost:5173` and complete **Create Initial Administrator** (`min 10 chars` password).
2. **One-Time Interactive CLI:**
   ```powershell
   .\.venv\Scripts\python.exe -m backend.app.bootstrap_admin
   ```
3. **One-Time Environment Variables:** Set `INITIAL_ADMIN_USERNAME` and `INITIAL_ADMIN_PASSWORD` locally on first startup, then remove them after initialization.

### Creating Additional Users
Sign in as Administrator and open **Users & RBAC** (`POST /api/auth/users`) to create `compliance_manager`, `control_owner`, `auditor`, `management`, or additional `administrator` accounts, or activate/deactivate existing users.

### Optional Fictional Demo Data (`Acme Cloud Solutions` & `Northstar FinTech`)
To populate the fictional demo tenants in local development only (refused when `ENVIRONMENT=production`):
```powershell
.\.venv\Scripts\python.exe -m backend.app.seed_demo
```

---

## Development & Testing

### Start Development Servers
```powershell
# Terminal 1 — Backend (http://127.0.0.1:8000)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000

# Terminal 2 — Frontend (http://localhost:5173)
cd frontend
npm run dev
```

### Run Backend Tests & Frontend Lint/Build
```powershell
# Backend tests (G-01..G-16 + security/bootstrap/key lifecycle tests)
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Frontend lint & production build
cd frontend
npm run lint
npm run build
```

---

## Security Considerations

- **No Hardcoded Credentials:** Static `Demo@2026!` passwords and unauthenticated `/api/auth/demo-accounts` enumeration have been removed.
- **Fail-Closed Production Settings:** `GrcSettings.validate_runtime_security` blocks startup if `ENVIRONMENT=production` lacks a strong `JWT_SECRET_KEY`, valid `GRC_EVIDENCE_KEY`, or explicit non-wildcard `GRC_CORS_ORIGINS`.
- **Password & Session Security:** `bcrypt` password hashing and HS256 JWT tokens.
- **Multi-Tenant Isolation & Server-Side RBAC:** Every endpoint enforces `organization_id` boundaries (`HTTP 403` cross-tenant) and `require_permission(...)`.
- **Encrypted Storage & Safe Uploads:** 15 MB upload limit on both new evidence and new versions, filename sanitization, SHA-256 checksums, and Fernet encryption at rest.

---

## Screenshots

_Screenshots are not included in this repository upload yet. Add captured images under `docs/screenshots/` when ready:_
- `[Placeholder] Initial Administrator Bootstrap & Sign-In`
- `[Placeholder] Live ISO 27001 Readiness Dashboard`
- `[Placeholder] Clauses 4–10 & 93 Annex A Controls Checklist`
- `[Placeholder] Encrypted Evidence Vault & Risk Register`
- `[Placeholder] Audits, CAPA & Report Exports`

---

## Known Limitations

1. Uses `Base.metadata.create_all` rather than Alembic migrations.
2. Uses `oxlint` and Vite production builds for frontend verification; no automated browser/DOM test suite is configured for `frontend/`.
3. Does not send external email notifications for overdue CAPAs/audits (tracked in-app on the dashboard).

---

## Roadmap (Planned / Not Yet Implemented)

- Add Alembic database migrations.
- Add automated frontend component and E2E tests.
- Add email/webhook notifications for overdue NCs and policy reviews.
- Add optional framework crosswalks (e.g., SOC 2, NIST CSF) while keeping ISO/IEC 27001:2022 as core.

---

## License

No open-source license (`LICENSE` file) has been selected or added to this repository yet. All rights reserved by the repository owner pending explicit license selection.
