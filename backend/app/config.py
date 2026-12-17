"""Runtime configuration and fail-closed production security checks for ISO27001 GRC."""

import os
from pathlib import Path
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import BaseModel, Field, model_validator

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEV_DEFAULT_JWT_SECRET = "iso27001-grc-dev-only-jwt-secret-change-before-prod"
_INSECURE_MARKERS = ("dev-only", "change-in-prod", "change-before-prod", "change-me", "placeholder")


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class GrcSettings(BaseModel):
    environment: Literal["development", "production"] = "development"
    debug: bool = False
    database_url: str = "sqlite:///./iso27001_grc.db"
    jwt_secret_key: str = DEV_DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_hours: int = 24
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    grc_storage_dir: str = str(BASE_DIR / "backend" / "storage_files")
    grc_evidence_key: str = ""
    initial_admin_username: str = ""
    initial_admin_password: str = ""
    initial_admin_full_name: str = "ISMS Administrator"
    initial_admin_org_name: str = "My Organisation"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_runtime_security(self) -> "GrcSettings":
        if self.environment == "production":
            if self.debug:
                raise ValueError("DEBUG/GRC_DEBUG cannot be enabled when ENVIRONMENT=production.")
            secret = self.jwt_secret_key.strip()
            lowered = secret.lower()
            if (
                not secret
                or len(secret) < 32
                or secret == DEV_DEFAULT_JWT_SECRET
                or any(marker in lowered for marker in _INSECURE_MARKERS)
            ):
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a strong 32+ character secret when ENVIRONMENT=production; "
                    "the development default is rejected."
                )
            if "*" in self.cors_origin_list:
                raise ValueError("Wildcard '*' CORS origins are not allowed in production.")
            ev_key = self.grc_evidence_key.strip()
            if not ev_key:
                raise ValueError("GRC_EVIDENCE_KEY must be configured explicitly when ENVIRONMENT=production.")
            try:
                Fernet(ev_key.encode("utf-8"))
            except Exception as exc:
                raise ValueError("GRC_EVIDENCE_KEY is not a valid Fernet key.") from exc
        return self


def get_settings() -> GrcSettings:
    """Build settings dynamically from current environment variables."""
    return GrcSettings(
        environment=(os.getenv("GRC_ENVIRONMENT") or os.getenv("ENVIRONMENT") or "development").strip().lower(),
        debug=_parse_bool(os.getenv("GRC_DEBUG") or os.getenv("DEBUG"), default=False),
        database_url=(os.getenv("DATABASE_URL") or os.getenv("GRC_DATABASE_URL") or "sqlite:///./iso27001_grc.db").strip(),
        jwt_secret_key=(os.getenv("JWT_SECRET_KEY") or os.getenv("GRC_JWT_SECRET_KEY") or DEV_DEFAULT_JWT_SECRET).strip(),
        cors_origins=(
            os.getenv("GRC_CORS_ORIGINS")
            or os.getenv("CORS_ORIGINS")
            or "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
        ),
        grc_storage_dir=os.getenv("GRC_STORAGE_DIR") or str(BASE_DIR / "backend" / "storage_files"),
        grc_evidence_key=(os.getenv("GRC_EVIDENCE_KEY") or "").strip(),
        initial_admin_username=(os.getenv("INITIAL_ADMIN_USERNAME") or os.getenv("INITIAL_ADMIN_EMAIL") or "").strip(),
        initial_admin_password=os.getenv("INITIAL_ADMIN_PASSWORD") or "",
        initial_admin_full_name=(os.getenv("INITIAL_ADMIN_FULL_NAME") or "ISMS Administrator").strip(),
        initial_admin_org_name=(os.getenv("INITIAL_ADMIN_ORG_NAME") or "My Organisation").strip(),
    )
