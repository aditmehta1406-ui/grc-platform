from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..audit_logger import record_audit_event
from ..auth import (
    BootstrapConflictError,
    ROLE_LABELS,
    ROLE_PERMISSIONS,
    bootstrap_initial_admin,
    create_access_token,
    get_current_user,
    has_admin_account,
    hash_password,
    require_permission,
    verify_password,
)
from ..database import get_db
from ..models import Organization, User
from ..schemas import (
    BootstrapAdminRequest,
    LoginRequest,
    LoginResponse,
    UserCreateRequest,
    UserOut,
    UserSummaryOut,
    UserUpdateRequest,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication & Users"])


def build_user_out(user: User, db: Session) -> UserOut:
    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    return UserOut(
        id=user.id,
        organization_id=user.organization_id,
        organization_name=org.name if org else "",
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        role_label=ROLE_LABELS.get(user.role, user.role),
        permissions=ROLE_PERMISSIONS.get(user.role, []),
        is_active=user.is_active,
    )


@router.get("/bootstrap-status")
def bootstrap_status(db: Session = Depends(get_db)):
    """Report whether an initial administrator has already been created."""
    return {"admin_exists": has_admin_account(db)}


@router.post("/bootstrap-admin", response_model=LoginResponse, status_code=status.HTTP_201_CREATED)
def bootstrap_admin(payload: BootstrapAdminRequest, db: Session = Depends(get_db)):
    """One-time initial administrator creation when no administrator exists."""
    if has_admin_account(db):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Initial administrator already exists; bootstrap is disabled.",
        )
    try:
        admin = bootstrap_initial_admin(
            db,
            email_or_username=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            organization_name=payload.organization_name,
        )
    except BootstrapConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    record_audit_event(
        db,
        admin,
        entity_type="user",
        entity_id=admin.id,
        action="bootstrap_admin",
        old_value=None,
        new_value={"email": admin.email, "role": admin.role},
        details=f"Bootstrapped initial administrator {admin.email}",
    )
    db.commit()
    token = create_access_token(admin)
    return LoginResponse(access_token=token, user=build_user_out(admin, db))


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email, User.is_active == True).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=build_user_out(user, db))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_user_out(current_user, db)


@router.get("/owners", response_model=list[UserSummaryOut])
def list_org_owners(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    users = (
        db.query(User)
        .filter(User.organization_id == current_user.organization_id, User.is_active == True)
        .order_by(User.full_name.asc())
        .all()
    )
    return [
        UserSummaryOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            role_label=ROLE_LABELS.get(u.role, u.role),
            is_active=u.is_active,
        )
        for u in users
    ]


@router.get("/users", response_model=list[UserSummaryOut])
def list_users(
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    users = (
        db.query(User)
        .filter(User.organization_id == current_user.organization_id)
        .order_by(User.id.asc())
        .all()
    )
    return [
        UserSummaryOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            role_label=ROLE_LABELS.get(u.role, u.role),
            is_active=u.is_active,
        )
        for u in users
    ]


@router.post("/users", response_model=UserSummaryOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="A user with this email already exists.")
    user = User(
        organization_id=current_user.organization_id,
        email=email,
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_event(
        db,
        current_user,
        entity_type="user",
        entity_id=user.id,
        action="create_user",
        old_value=None,
        new_value={"email": user.email, "role": user.role},
        details=f"Created user {user.email} with role {user.role}",
    )
    db.commit()
    db.refresh(user)
    return UserSummaryOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        role_label=ROLE_LABELS.get(user.role, user.role),
        is_active=user.is_active,
    )


@router.patch("/users/{user_id}", response_model=UserSummaryOut)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    target = (
        db.query(User)
        .filter(User.id == user_id, User.organization_id == current_user.organization_id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    old_val = {"role": target.role, "is_active": target.is_active, "full_name": target.full_name}
    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        if target.id == current_user.id and payload.is_active is False:
            raise HTTPException(status_code=400, detail="Cannot deactivate your own administrator account.")
        target.is_active = payload.is_active
    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()

    record_audit_event(
        db,
        current_user,
        entity_type="user",
        entity_id=target.id,
        action="update_user",
        old_value=old_val,
        new_value={"role": target.role, "is_active": target.is_active, "full_name": target.full_name},
        details=f"Updated user {target.email}",
    )
    db.commit()
    db.refresh(target)
    return UserSummaryOut(
        id=target.id,
        email=target.email,
        full_name=target.full_name,
        role=target.role,
        role_label=ROLE_LABELS.get(target.role, target.role),
        is_active=target.is_active,
    )
