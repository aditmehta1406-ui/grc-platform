from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import maybe_bootstrap_admin_from_env
from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import (
    audit_log_router,
    audit_router,
    auth_router,
    checklist_router,
    dashboard_router,
    evidence_router,
    org_router,
    policy_router,
    reports_router,
    risk_router,
    soa_router,
)
from .seed import ensure_standard_catalog


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_standard_catalog(db)
        maybe_bootstrap_admin_from_env(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    application = FastAPI(
        title="ISO/IEC 27001:2022 Compliance & ISMS Management Platform (GRC)",
        description="Structured ISMS readiness, gap assessment, risk management, SoA, evidence, audit, and reporting platform.",
        version="4.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    application.include_router(auth_router.router)
    application.include_router(org_router.router)
    application.include_router(checklist_router.router)
    application.include_router(evidence_router.router)
    application.include_router(risk_router.router)
    application.include_router(soa_router.router)
    application.include_router(policy_router.router)
    application.include_router(audit_router.router)
    application.include_router(audit_log_router.router)
    application.include_router(dashboard_router.router)
    application.include_router(reports_router.router)

    @application.get("/api/health")
    def health():
        return {
            "status": "ok",
            "version": "V4",
            "edition": "ISO/IEC 27001:2022",
            "disclaimer": "Readiness assessment & ISMS management tool only; does not grant formal ISO/IEC 27001 certification.",
        }

    return application


app = create_app()
