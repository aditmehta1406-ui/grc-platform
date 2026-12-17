# Architecture & Data-Flow Diagrams

## 1. System Architecture
```mermaid
flowchart LR
    UI["React SPA (Vite + Router)"] -->|"JWT Bearer / JSON / Multipart"| API["FastAPI REST Backend"]
    API --> AUTH["RBAC & JWT Guard (auth.py)"]
    AUTH --> ROUTERS["Domain Routers (Org, Checklist, Evidence, Risk, SoA, Policy, Audit, Reports, AuditLog)"]
    ROUTERS --> ORM["SQLAlchemy ORM (Tenant-Isolated Queries)"]
    ORM --> DB[("SQLite Demo DB / PostgreSQL")]
    ROUTERS --> CRYPT["Fernet AES Storage Helper (storage.py)"]
    CRYPT --> DISK[("Encrypted Evidence Vault")]
    ROUTERS --> LOG["Traceability Audit Logger (audit_logger.py)"]
    LOG --> ORM
```

## 2. Core ISMS Data-Flow
```mermaid
flowchart TD
    O["1. Organisation Onboarding & Scope (Clause 4)"] --> C["2. Clause 4-10 & 93 Annex A Controls Assessment"]
    C -->|"Attach Versioned Encrypted Proof"| E["3. Evidence Repository (SHA-256 + AES)"]
    C -->|"Included / Excluded + Rationale"| S["4. Statement of Applicability (SoA)"]
    C -->|"Identify Gaps"| R["5. Risk Register (L x I = Score & Rating)"]
    R --> T["6. Risk Treatment Plan & Residual Acceptance"]
    C --> P["7. Policy & Procedure Repository"]
    C --> A["8. Internal Audit -> Nonconformities -> CAPA"]
    A -->|"Root Cause + Effectiveness Verification Gate"| CL["Verified NC Closure"]
    C & R & E & A --> D["9. Live Readiness Dashboard & Overdue Tracker"]
    D --> EXP["10. PDF & Excel Reports (Readiness Disclaimer)"]
```
