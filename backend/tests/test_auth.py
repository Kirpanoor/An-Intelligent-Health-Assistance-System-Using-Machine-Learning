"""
Phase 2 — Authentication and RBAC Tests.

Covers:
  - User registration (PATIENT, DOCTOR, ADMIN)
  - Registration validation (duplicate email, weak password, missing license)
  - Login (success, wrong password, unknown email)
  - JWT access token structure and claims
  - /api/v1/auth/me (authenticated, unauthenticated)
  - Role isolation: PATIENT cannot access DOCTOR-only routes
  - Role isolation: DOCTOR cannot access ADMIN-only routes
  - Token tampering / invalid token rejection

All tests use an in-memory SQLite database via StaticPool (so all connections
share the same in-memory database instance), ensuring they never touch
the production health_system.db file.
"""

import pytest
from fastapi.testclient import TestClient
from fastapi import APIRouter, Depends
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

# ─── Import ALL models first so SQLAlchemy Base has full metadata ──────────────
import app.models  # noqa: F401

from app.core.database import Base, get_db
from app.core.deps import require_roles
from app.models.user import UserRole
from app.main import app


# ─── In-memory test database with StaticPool ──────────────────────────────────
# StaticPool ensures every SQLAlchemy connection/session shares the SAME
# underlying sqlite3 connection, which is critical for in-memory SQLite tests.

_test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_test_engine)


def override_get_db():
    """Yields a session backed by the shared in-memory test engine."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── Register RBAC test routes at module load (before any fixture) ─────────────

def _register_rbac_routes_if_needed():
    """Add four role-guarded test routes to the live app, idempotently."""
    existing = {getattr(r, "path", None) for r in app.routes}
    if "/test-rbac/patient-only" in existing:
        return

    test_router = APIRouter(prefix="/test-rbac")

    @test_router.get("/patient-only")
    def patient_only(user=Depends(require_roles([UserRole.PATIENT]))):
        return {"role": user.role, "access": "granted"}

    @test_router.get("/doctor-only")
    def doctor_only(user=Depends(require_roles([UserRole.DOCTOR]))):
        return {"role": user.role, "access": "granted"}

    @test_router.get("/admin-only")
    def admin_only(user=Depends(require_roles([UserRole.ADMIN]))):
        return {"role": user.role, "access": "granted"}

    @test_router.get("/doctor-or-admin")
    def doctor_or_admin(user=Depends(require_roles([UserRole.DOCTOR, UserRole.ADMIN]))):
        return {"role": user.role, "access": "granted"}

    app.include_router(test_router)


# Register routes at module import time so they exist regardless of fixture ordering
_register_rbac_routes_if_needed()


# ─── Main test fixture ─────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def auth_client():
    """
    Provides a TestClient backed by a fresh in-memory SQLite database.
    All tables are created once per module; the DB override is set before
    the TestClient context manager opens the ASGI app.
    """
    # Create all tables on the in-memory engine (models already imported above)
    Base.metadata.create_all(bind=_test_engine)

    # Override FastAPI's DB dependency to use our in-memory engine
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        yield c

    # Cleanup
    Base.metadata.drop_all(bind=_test_engine)
    app.dependency_overrides.pop(get_db, None)


# ─── Registration ──────────────────────────────────────────────────────────────

class TestRegistration:

    def test_register_patient_success(self, auth_client):
        """A PATIENT can register with valid credentials."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "patient@example.com",
            "password": "SecurePass1",
            "full_name": "Alice Patient",
            "role": "PATIENT",
        })
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["email"] == "patient@example.com"
        assert data["role"] == "PATIENT"
        assert data["is_active"] is True
        assert "id" in data

    def test_register_doctor_success(self, auth_client):
        """A DOCTOR can register when license_number is supplied."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "doctor@example.com",
            "password": "SecurePass1",
            "full_name": "Dr. Bob Smith",
            "role": "DOCTOR",
            "license_number": "LIC-12345",
            "specialization": "Dermatology",
        })
        assert resp.status_code == 201, resp.text
        assert resp.json()["role"] == "DOCTOR"

    def test_register_admin_success(self, auth_client):
        """An ADMIN account can be created."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "admin@example.com",
            "password": "AdminPass1",
            "full_name": "Carol Admin",
            "role": "ADMIN",
        })
        assert resp.status_code == 201, resp.text
        assert resp.json()["role"] == "ADMIN"

    def test_register_duplicate_email_rejected(self, auth_client):
        """Re-registering with the same email returns HTTP 409."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "patient@example.com",
            "password": "SecurePass1",
            "full_name": "Duplicate User",
            "role": "PATIENT",
        })
        assert resp.status_code == 409
        assert "already exists" in resp.json()["detail"]

    def test_register_weak_password_rejected(self, auth_client):
        """A password without an uppercase letter is rejected with HTTP 422."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "weak@example.com",
            "password": "alllowercase1",
            "full_name": "Weak User",
            "role": "PATIENT",
        })
        assert resp.status_code == 422

    def test_register_too_short_password_rejected(self, auth_client):
        """A password shorter than 8 characters is rejected with HTTP 422."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "short@example.com",
            "password": "Ab1",
            "full_name": "Short Pass",
            "role": "PATIENT",
        })
        assert resp.status_code == 422

    def test_register_doctor_without_license_rejected(self, auth_client):
        """A DOCTOR registration without license_number is rejected with HTTP 422."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "nolicense@example.com",
            "password": "SecurePass1",
            "full_name": "No License Doc",
            "role": "DOCTOR",
        })
        assert resp.status_code == 422
        assert "license_number" in resp.json()["detail"]

    def test_register_missing_full_name_rejected(self, auth_client):
        """Registration without full_name returns HTTP 422."""
        resp = auth_client.post("/api/v1/auth/register", json={
            "email": "noname@example.com",
            "password": "SecurePass1",
            "role": "PATIENT",
        })
        assert resp.status_code == 422


# ─── Login ─────────────────────────────────────────────────────────────────────

class TestLogin:

    def test_patient_login_success(self, auth_client):
        """A registered patient can log in and receives a JWT."""
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": "patient@example.com",
            "password": "SecurePass1",
        })
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["role"] == "PATIENT"
        assert data["email"] == "patient@example.com"
        assert data["full_name"] == "Alice Patient"
        assert data["expires_in_minutes"] > 0

    def test_doctor_login_success(self, auth_client):
        """A registered doctor can log in."""
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": "doctor@example.com",
            "password": "SecurePass1",
        })
        assert resp.status_code == 200, resp.text
        assert resp.json()["role"] == "DOCTOR"

    def test_admin_login_success(self, auth_client):
        """A registered admin can log in."""
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": "admin@example.com",
            "password": "AdminPass1",
        })
        assert resp.status_code == 200
        assert resp.json()["role"] == "ADMIN"

    def test_wrong_password_returns_401(self, auth_client):
        """An incorrect password returns HTTP 401."""
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": "patient@example.com",
            "password": "WrongPassword9",
        })
        assert resp.status_code == 401
        assert "Invalid" in resp.json()["detail"]

    def test_unknown_email_returns_401(self, auth_client):
        """An unregistered email returns HTTP 401 (not 404, to avoid enumeration)."""
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": "ghost@example.com",
            "password": "SomePass1",
        })
        assert resp.status_code == 401

    def test_missing_email_returns_422(self, auth_client):
        """Login without email field returns HTTP 422."""
        resp = auth_client.post("/api/v1/auth/login", json={
            "password": "SecurePass1",
        })
        assert resp.status_code == 422


# ─── JWT Token validation ──────────────────────────────────────────────────────

class TestJWTToken:

    def _get_patient_token(self, auth_client) -> str:
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": "patient@example.com",
            "password": "SecurePass1",
        })
        assert resp.status_code == 200, resp.text
        return resp.json()["access_token"]

    def test_token_is_non_empty_string(self, auth_client):
        token = self._get_patient_token(auth_client)
        assert isinstance(token, str)
        assert len(token) > 20

    def test_token_has_three_jwt_parts(self, auth_client):
        """JWT tokens consist of three Base64-encoded parts separated by dots."""
        token = self._get_patient_token(auth_client)
        parts = token.split(".")
        assert len(parts) == 3, "JWT must have header.payload.signature format"

    def test_token_decode_contains_correct_claims(self, auth_client):
        """Decoded JWT payload must contain sub, email, role, exp, iat."""
        import base64
        import json as _json

        token = self._get_patient_token(auth_client)
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (-len(payload_b64) % 4)
        payload = _json.loads(base64.urlsafe_b64decode(payload_b64))

        assert "sub" in payload
        assert "email" in payload
        assert payload["email"] == "patient@example.com"
        assert "role" in payload
        assert payload["role"] == "PATIENT"
        assert "exp" in payload
        assert "iat" in payload


# ─── /me endpoint ──────────────────────────────────────────────────────────────

class TestMeEndpoint:

    def _login(self, auth_client, email: str, password: str) -> str:
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": email, "password": password,
        })
        assert resp.status_code == 200, resp.text
        return resp.json()["access_token"]

    def test_me_returns_patient_profile(self, auth_client):
        """GET /me with a valid token returns the current user's profile."""
        token = self._login(auth_client, "patient@example.com", "SecurePass1")
        resp = auth_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["email"] == "patient@example.com"
        assert data["role"] == "PATIENT"
        assert data["is_active"] is True
        assert "id" in data

    def test_me_returns_doctor_profile(self, auth_client):
        """GET /me with a doctor token returns doctor's profile."""
        token = self._login(auth_client, "doctor@example.com", "SecurePass1")
        resp = auth_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "DOCTOR"

    def test_me_without_token_returns_4xx(self, auth_client):
        """GET /me without Authorization header returns HTTP 4xx (401 or 403)."""
        resp = auth_client.get("/api/v1/auth/me")
        assert resp.status_code in [401, 403]

    def test_me_with_invalid_token_returns_4xx(self, auth_client):
        """GET /me with a garbage token returns HTTP 4xx."""
        resp = auth_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer totally.invalid.token"},
        )
        assert resp.status_code in [401, 403]

    def test_me_with_tampered_token_rejected(self, auth_client):
        """A token with a tampered signature is rejected."""
        token = self._login(auth_client, "patient@example.com", "SecurePass1")
        parts = token.split(".")
        tampered = parts[0] + "." + parts[1] + ".invalidsignaturexxx"
        resp = auth_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tampered}"},
        )
        assert resp.status_code in [401, 403]


# ─── RBAC Role Isolation ───────────────────────────────────────────────────────

class TestRBACIsolation:
    """
    Verifies role-based access control isolates PATIENT, DOCTOR, ADMIN correctly.
    Routes were registered at module load time above.
    """

    def _login(self, auth_client, email: str, password: str) -> str:
        resp = auth_client.post("/api/v1/auth/login", json={
            "email": email, "password": password,
        })
        assert resp.status_code == 200, f"Login failed: {resp.text}"
        return resp.json()["access_token"]

    def _headers(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    # ── PATIENT access ──────────────────────────────────────────────────────

    def test_patient_can_access_patient_route(self, auth_client):
        token = self._login(auth_client, "patient@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/patient-only", headers=self._headers(token))
        assert resp.status_code == 200
        assert resp.json()["role"] == "PATIENT"

    def test_patient_denied_doctor_route(self, auth_client):
        token = self._login(auth_client, "patient@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/doctor-only", headers=self._headers(token))
        assert resp.status_code == 403

    def test_patient_denied_admin_route(self, auth_client):
        token = self._login(auth_client, "patient@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/admin-only", headers=self._headers(token))
        assert resp.status_code == 403

    def test_patient_denied_doctor_or_admin_route(self, auth_client):
        token = self._login(auth_client, "patient@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/doctor-or-admin", headers=self._headers(token))
        assert resp.status_code == 403

    # ── DOCTOR access ───────────────────────────────────────────────────────

    def test_doctor_can_access_doctor_route(self, auth_client):
        token = self._login(auth_client, "doctor@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/doctor-only", headers=self._headers(token))
        assert resp.status_code == 200
        assert resp.json()["role"] == "DOCTOR"

    def test_doctor_denied_patient_route(self, auth_client):
        token = self._login(auth_client, "doctor@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/patient-only", headers=self._headers(token))
        assert resp.status_code == 403

    def test_doctor_denied_admin_route(self, auth_client):
        token = self._login(auth_client, "doctor@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/admin-only", headers=self._headers(token))
        assert resp.status_code == 403

    def test_doctor_can_access_doctor_or_admin_route(self, auth_client):
        token = self._login(auth_client, "doctor@example.com", "SecurePass1")
        resp = auth_client.get("/test-rbac/doctor-or-admin", headers=self._headers(token))
        assert resp.status_code == 200

    # ── ADMIN access ────────────────────────────────────────────────────────

    def test_admin_can_access_admin_route(self, auth_client):
        token = self._login(auth_client, "admin@example.com", "AdminPass1")
        resp = auth_client.get("/test-rbac/admin-only", headers=self._headers(token))
        assert resp.status_code == 200
        assert resp.json()["role"] == "ADMIN"

    def test_admin_denied_patient_route(self, auth_client):
        token = self._login(auth_client, "admin@example.com", "AdminPass1")
        resp = auth_client.get("/test-rbac/patient-only", headers=self._headers(token))
        assert resp.status_code == 403

    def test_admin_denied_doctor_route(self, auth_client):
        token = self._login(auth_client, "admin@example.com", "AdminPass1")
        resp = auth_client.get("/test-rbac/doctor-only", headers=self._headers(token))
        assert resp.status_code == 403

    def test_admin_can_access_doctor_or_admin_route(self, auth_client):
        token = self._login(auth_client, "admin@example.com", "AdminPass1")
        resp = auth_client.get("/test-rbac/doctor-or-admin", headers=self._headers(token))
        assert resp.status_code == 200

    # ── Unauthenticated access ───────────────────────────────────────────────

    def test_unauthenticated_patient_route_returns_4xx(self, auth_client):
        """No token → FastAPI HTTPBearer returns 401 or 403."""
        resp = auth_client.get("/test-rbac/patient-only")
        assert resp.status_code in [401, 403]

    def test_unauthenticated_admin_route_returns_4xx(self, auth_client):
        """No token → FastAPI HTTPBearer returns 401 or 403."""
        resp = auth_client.get("/test-rbac/admin-only")
        assert resp.status_code in [401, 403]


# ─── Security module unit tests ────────────────────────────────────────────────

class TestPasswordHashing:

    def test_hash_is_not_plaintext(self):
        from app.core.security import hash_password
        hashed = hash_password("MySecret1")
        assert hashed != "MySecret1"
        assert len(hashed) > 20

    def test_verify_correct_password(self):
        from app.core.security import hash_password, verify_password
        pw = "TestPassword1"
        hashed = hash_password(pw)
        assert verify_password(pw, hashed) is True

    def test_verify_wrong_password(self):
        from app.core.security import hash_password, verify_password
        hashed = hash_password("CorrectPass1")
        assert verify_password("WrongPass1", hashed) is False

    def test_empty_password_raises(self):
        from app.core.security import hash_password
        with pytest.raises(ValueError):
            hash_password("")

    def test_empty_inputs_to_verify_returns_false(self):
        from app.core.security import verify_password
        assert verify_password("", "some_hash") is False
        assert verify_password("some_pass", "") is False

    def test_password_strength_validator_rejects_short(self):
        from app.core.security import validate_password_strength
        error = validate_password_strength("Ab1")
        assert error is not None
        assert "8" in error

    def test_password_strength_validator_rejects_no_uppercase(self):
        from app.core.security import validate_password_strength
        error = validate_password_strength("alllower1")
        assert error is not None

    def test_password_strength_validator_rejects_no_digit(self):
        from app.core.security import validate_password_strength
        error = validate_password_strength("NoDigitPass")
        assert error is not None

    def test_password_strength_validator_accepts_valid(self):
        from app.core.security import validate_password_strength
        assert validate_password_strength("ValidPass1") is None


class TestJWTSecurity:

    def test_create_and_decode_token(self):
        from app.core.security import create_access_token, decode_access_token
        token = create_access_token(subject="user-123", role="PATIENT", email="x@y.com")
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "user-123"
        assert payload["role"] == "PATIENT"
        assert payload["email"] == "x@y.com"

    def test_decode_invalid_token_returns_none(self):
        from app.core.security import decode_access_token
        assert decode_access_token("not.a.token") is None

    def test_decode_tampered_token_returns_none(self):
        from app.core.security import create_access_token, decode_access_token
        token = create_access_token(subject="u1", role="ADMIN", email="a@b.com")
        parts = token.split(".")
        tampered = parts[0] + "." + parts[1] + ".badsignature"
        assert decode_access_token(tampered) is None
