from datetime import datetime, timedelta, timezone
import threading
from typing import Callable, Iterable

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import Organization, SystemSetting, User

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24
BOOTSTRAP_SETTING_KEY = "initial_admin_bootstrapped"
_BOOTSTRAP_LOCK = threading.Lock()


class BootstrapConflictError(ValueError):
    """Raised when an initial administrator already exists."""

security = HTTPBearer(auto_error=False)

ROLE_LABELS = {
    "administrator": "Administrator",
    "compliance_manager": "Compliance Manager",
    "control_owner": "Control Owner",
    "auditor": "Auditor",
    "management": "Management (Read-Only)",
}

ROLE_PERMISSIONS = {
    "administrator": [
        "org:read", "org:write",
        "checklist:read", "checklist:write", "checklist:comment",
        "users:manage", "audit_logs:read",
        "evidence:read", "evidence:write",
        "risk:read", "risk:write", "risk:approve_residual",
        "soa:read", "soa:write",
        "policy:read", "policy:write",
        "audit:read", "audit:write", "audit:verify",
        "reports:read", "reports:export",
    ],
    "compliance_manager": [
        "org:read", "org:write",
        "checklist:read", "checklist:write", "checklist:comment",
        "audit_logs:read",
        "evidence:read", "evidence:write",
        "risk:read", "risk:write", "risk:approve_residual",
        "soa:read", "soa:write",
        "policy:read", "policy:write",
        "audit:read",
        "reports:read", "reports:export",
    ],
    "control_owner": [
        "org:read",
        "checklist:read", "checklist:write",
        "evidence:read", "evidence:write",
        "risk:read", "risk:update_treatment",
        "soa:read",
        "policy:read",
        "audit:read",
        "reports:read",
    ],
    "auditor": [
        "org:read",
        "checklist:read", "checklist:comment",
        "audit_logs:read",
        "evidence:read",
        "risk:read",
        "soa:read",
        "policy:read",
        "audit:read", "audit:write", "audit:verify",
        "reports:read", "reports:export",
    ],
    "management": [
        "org:read",
        "checklist:read",
        "evidence:read",
        "risk:read",
        "soa:read",
        "policy:read",
        "audit:read",
        "reports:read", "reports:export",
    ],
}


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def validate_password_strength(password: str) -> None:
    if len(password or "") < 10:
        raise ValueError("Administrator password must be at least 10 characters long.")


def create_access_token(user: User) -> str:
    cfg = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(hours=cfg.access_token_expire_hours)
    payload = {
        "sub": str(user.id),
        "org_id": user.organization_id,
        "role": user.role,
        "email": user.email,
        "exp": expire,
    }
    return jwt.encode(payload, cfg.jwt_secret_key, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )
    token = credentials.credentials
    cfg = get_settings()
    try:
        payload = jwt.decode(token, cfg.jwt_secret_key, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def has_permission(user: User, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(user.role, [])


def require_permission(permission: str) -> Callable:
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if not has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ROLE_LABELS.get(current_user.role, current_user.role)}' is not permitted to perform this action ({permission}).",
            )
        return current_user

    return dependency


def require_roles(roles: Iterable[str]) -> Callable:
    allowed = set(roles)

    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ROLE_LABELS.get(current_user.role, current_user.role)}' does not have access to this resource.",
            )
        return current_user

    return dependency


def has_admin_account(db: Session) -> bool:
    """Return True if an administrator already exists or initial bootstrap completed."""
    admin_exists = db.query(User).filter(User.role == "administrator").first() is not None
    flag = db.query(SystemSetting).filter(SystemSetting.key == BOOTSTRAP_SETTING_KEY).first()
    return admin_exists or (flag is not None and flag.value == "true")


def bootstrap_initial_admin(
    db: Session,
    email_or_username: str,
    password: str,
    full_name: str = "ISMS Administrator",
    organization_name: str = "My Organisation",
) -> User:
    """Atomically create the initial organisation, ISMS assessments, and single initial administrator."""
    clean_login = (email_or_username or "").strip().lower()
    if len(clean_login) < 3 or any(ch.isspace() for ch in clean_login):
        raise ValueError("Administrator username/email must be at least 3 non-whitespace characters.")

    validate_password_strength(password)
    pw_hash = hash_password(password)

    from .seed import ensure_org_assessments, ensure_standard_catalog

    with _BOOTSTRAP_LOCK:
        if has_admin_account(db):
            raise BootstrapConflictError("Initial administrator already exists; bootstrap is disabled.")

        if db.query(User).filter(User.email == clean_login).first() is not None:
            raise BootstrapConflictError("A user with this identifier already exists.")

        try:
            # Acquire sentinel primary key inside this single transaction before inserting org/admin
            db.add(SystemSetting(key=BOOTSTRAP_SETTING_KEY, value="true"))
            db.flush()

            ensure_standard_catalog(db)
            org = db.query(Organization).order_by(Organization.id.asc()).first()
            if org is None:
                org = Organization(
                    name=(organization_name or "My Organisation").strip(),
                    standard_edition="ISO/IEC 27001:2022",
                    scope_statement="Initial ISMS scope — configure in Organisation Onboarding.",
                )
                db.add(org)
                db.flush()

            admin = User(
                organization_id=org.id,
                email=clean_login,
                full_name=(full_name or "ISMS Administrator").strip(),
                role="administrator",
                password_hash=pw_hash,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)

            ensure_org_assessments(db, org.id, default_owner_id=admin.id)
            return admin
        except IntegrityError as exc:
            db.rollback()
            raise BootstrapConflictError("Initial administrator already exists; bootstrap is disabled.") from exc


def maybe_bootstrap_admin_from_env(db: Session) -> bool:
    """One-time env bootstrap when INITIAL_ADMIN_USERNAME and INITIAL_ADMIN_PASSWORD are supplied."""
    cfg = get_settings()
    env_user = cfg.initial_admin_username.strip()
    env_pw = cfg.initial_admin_password
    if not env_user or not env_pw:
        return False
    if has_admin_account(db):
        return False
    bootstrap_initial_admin(
        db,
        email_or_username=env_user,
        password=env_pw,
        full_name=cfg.initial_admin_full_name,
        organization_name=cfg.initial_admin_org_name,
    )
    return True
