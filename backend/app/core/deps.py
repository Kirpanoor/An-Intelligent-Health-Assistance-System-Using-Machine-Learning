"""
FastAPI dependency injection utilities for authentication and role-based access control.

Provides:
  - get_current_user  : Validates Bearer JWT and returns the authenticated User ORM object.
  - require_roles     : Factory that returns a dependency enforcing one or more UserRole values.
  - get_current_active_user : Convenience shortcut — any authenticated, active user.
  - require_patient   : Shortcut for PATIENT-only routes.
  - require_doctor    : Shortcut for DOCTOR-only routes.
  - require_admin     : Shortcut for ADMIN-only routes.
"""

from typing import List
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User, UserRole

# Bearer token extractor — FastAPI OpenAPI integration
_bearer = HTTPBearer(auto_error=True)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """
    Validates the Authorization: Bearer <token> header, decodes the JWT,
    and returns the corresponding User ORM instance.

    Raises HTTP 401 if token is missing, malformed, or expired.
    Raises HTTP 401 if the user is no longer present in the database.
    Raises HTTP 403 if the account is deactivated.
    """
    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id: str = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token payload is missing subject claim.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user: User = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact support.",
        )

    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Dependency that returns any authenticated active user, regardless of role.
    Use this on routes accessible by all authenticated users.
    """
    return current_user


def require_roles(allowed_roles: List[UserRole]):
    """
    Dependency factory for role-based access control.

    Usage:
        @router.get("/admin-only", dependencies=[Depends(require_roles([UserRole.ADMIN]))])

    Returns a FastAPI-compatible dependency function that checks the current
    user's role against the allowed_roles list and raises HTTP 403 if denied.
    """
    def _role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in [r.value for r in allowed_roles]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Access denied. Required role(s): "
                    f"{[r.value for r in allowed_roles]}. "
                    f"Your role: {current_user.role}."
                ),
            )
        return current_user

    return _role_checker


# ─── Convenience role shortcuts ────────────────────────────────────────────────

def require_patient(current_user: User = Depends(require_roles([UserRole.PATIENT]))) -> User:
    """Dependency: only PATIENT role is permitted."""
    return current_user


def require_doctor(current_user: User = Depends(require_roles([UserRole.DOCTOR]))) -> User:
    """Dependency: only DOCTOR role is permitted."""
    return current_user


def require_admin(current_user: User = Depends(require_roles([UserRole.ADMIN]))) -> User:
    """Dependency: only ADMIN role is permitted."""
    return current_user


def require_doctor_or_admin(
    current_user: User = Depends(require_roles([UserRole.DOCTOR, UserRole.ADMIN]))
) -> User:
    """Dependency: DOCTOR or ADMIN role is permitted (e.g., clinical record review)."""
    return current_user
