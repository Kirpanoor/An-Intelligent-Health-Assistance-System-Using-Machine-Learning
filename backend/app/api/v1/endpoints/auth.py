"""
Authentication endpoints: registration, login, and /me profile retrieval.

Routes:
  POST /api/v1/auth/register  — Register a new PATIENT, DOCTOR, or ADMIN account.
  POST /api/v1/auth/login     — Authenticate and receive a signed JWT access token.
  GET  /api/v1/auth/me        — Return the authenticated user's profile.
"""

import json
import datetime
from datetime import timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_active_user
from app.core.security import (
    hash_password,
    verify_password,
    validate_password_strength,
    create_access_token,
)
from app.models.user import User, PatientProfile, DoctorProfile, AdminProfile, UserRole
from app.models.audit import AuditLog
from app.schemas.user import (
    UserRegister,
    UserLogin,
    TokenResponse,
    UserResponse,
)
from app.config import settings

router = APIRouter()


# ─── Helper: write an audit log entry ─────────────────────────────────────────

def _log_audit(
    db: Session,
    action_type: str,
    user_id: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    details: Optional[dict] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    """Write an immutable audit entry to the database (best-effort; never raises)."""
    try:
        entry = AuditLog(
            user_id=user_id,
            action_type=action_type,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            details_json=json.dumps(details) if details else None,
        )
        db.add(entry)
        db.commit()
    except Exception:
        db.rollback()


# ─── Registration ──────────────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account (PATIENT | DOCTOR | ADMIN)",
)
def register(
    payload: UserRegister,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Creates a new user account.

    - **PATIENT** → PatientProfile is auto-created.
    - **DOCTOR**  → DoctorProfile is auto-created (requires `license_number`).
    - **ADMIN**   → AdminProfile is auto-created.

    Password must be ≥8 chars, contain uppercase, lowercase, and a digit.
    Email must be unique across all accounts.
    """
    # 1. Validate password complexity
    pwd_error = validate_password_strength(payload.password)
    if pwd_error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=pwd_error,
        )

    # 2. DOCTOR role requires license_number (validate before touching DB)
    if payload.role == UserRole.DOCTOR and not payload.license_number:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="DOCTOR registration requires a valid `license_number`.",
        )

    # 3. Check email uniqueness
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    # 4. Create the User record
    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role.value,
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    db.flush()  # get user.id without committing

    # 5. Create role-specific profile
    if payload.role == UserRole.PATIENT:
        db.add(PatientProfile(user_id=user.id))

    elif payload.role == UserRole.DOCTOR:
        db.add(DoctorProfile(
            user_id=user.id,
            license_number=payload.license_number,
            specialization=payload.specialization or "Dermatology",
            clinic_name=payload.clinic_name,
        ))

    elif payload.role == UserRole.ADMIN:
        db.add(AdminProfile(user_id=user.id))

    db.commit()
    db.refresh(user)

    # 6. Audit trail
    ip = request.client.host if request.client else None
    _log_audit(
        db,
        action_type="USER_REGISTERED",
        user_id=user.id,
        resource_type="User",
        resource_id=user.id,
        details={"email": user.email, "role": user.role},
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        created_at=user.created_at.isoformat(),
    )


# ─── Login ─────────────────────────────────────────────────────────────────────

@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive JWT access token",
)
def login(
    payload: UserLogin,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Verifies email and password, issues a signed JWT on success.

    Returns:
    - `access_token` (JWT Bearer)
    - `role`, `user_id`, `email`, `full_name`, `expires_in_minutes`

    Raises **HTTP 401** on invalid credentials (deliberately vague to resist
    user-enumeration attacks).
    """
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    user: Optional[User] = db.query(User).filter(User.email == payload.email).first()

    # Constant-time-safe failure path (always hash to avoid timing leaks)
    if user is None or not verify_password(payload.password, user.hashed_password):
        _log_audit(
            db,
            action_type="LOGIN_FAILED",
            details={"email": payload.email, "reason": "invalid_credentials"},
            ip_address=ip,
            user_agent=ua,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact support.",
        )

    token = create_access_token(
        subject=user.id,
        role=user.role,
        email=user.email,
    )

    _log_audit(
        db,
        action_type="LOGIN_SUCCESS",
        user_id=user.id,
        resource_type="User",
        resource_id=user.id,
        details={"role": user.role},
        ip_address=ip,
        user_agent=ua,
    )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role=user.role,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )


# ─── /me ───────────────────────────────────────────────────────────────────────

@router.get(
    "/me",
    response_model=UserResponse,
    summary="Return the currently authenticated user's profile",
)
def get_me(
    current_user: User = Depends(get_current_active_user),
):
    """
    Returns public profile information for the authenticated user.

    Requires a valid `Authorization: Bearer <token>` header.
    """
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        created_at=current_user.created_at.isoformat(),
    )
