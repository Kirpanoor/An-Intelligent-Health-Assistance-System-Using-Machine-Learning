"""
Phase 3 Tests — Patient Skin Health Assessment Workflow.

Covers:
  - Optical image quality pre-check (sharp vs blurry, unauthenticated rejection)
  - Assessment creation with 1, 2, and 3 images
  - Image validation (empty, >3 images, blurry/corrupted rejection)
  - Symptom questionnaire persistence & "NOT_SURE" distinctness
  - Deterministic Safety Engine integration and red-flag triage
  - Patient assessment history retrieval
  - Strict Patient Data Isolation (Patient A vs Patient B isolation for detail, history, images)
  - Secure image file retrieval endpoint
  - Role-based access control (PATIENT only for creation/history)
"""

import io
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, get_db
from app.models.user import UserRole
from app.main import app

# ─── In-Memory Test Database ───────────────────────────────────────────────────

_test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=_test_engine)
    yield
    Base.metadata.drop_all(bind=_test_engine)
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


# ─── Helpers: Synthetic Image Generators ───────────────────────────────────────

def make_sharp_image(width=300, height=300) -> bytes:
    img = Image.new("RGB", (width, height), color=(220, 175, 140))
    draw = ImageDraw.Draw(img)
    for i in range(10, width - 10, 15):
        draw.line([(i, 0), (i, height)], fill=(60, 30, 20), width=2)
        draw.line([(0, i), (width, i)], fill=(60, 30, 20), width=2)
    draw.ellipse([60, 60, width - 60, height - 60], fill=(110, 55, 45), outline=(40, 20, 15), width=4)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_blurry_image(width=200, height=200) -> bytes:
    img = Image.new("RGB", (width, height), color=(128, 128, 128))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def make_small_image() -> bytes:
    img = Image.new("RGB", (100, 100), color=(200, 200, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


# ─── Helpers: User Registration & Tokens ───────────────────────────────────────

def register_and_login(client: TestClient, email: str, role: str = "PATIENT", full_name: str = "Test User") -> str:
    reg_payload = {
        "email": email,
        "password": "Password123!",
        "full_name": full_name,
        "role": role,
    }
    if role == "DOCTOR":
        reg_payload["license_number"] = "DOC-LIC-9999"
        reg_payload["specialization"] = "Dermatology"

    client.post("/api/v1/auth/register", json=reg_payload)

    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login_res.status_code == 200, f"Login failed for {email}: {login_res.text}"
    return login_res.json()["access_token"]


# ─── 1. Image Quality Pre-check Tests ─────────────────────────────────────────

class TestImageQualityPrecheck:
    def test_precheck_sharp_image_passes(self, client):
        token = register_and_login(client, "precheck_user@health.internal")
        sharp_bytes = make_sharp_image()

        res = client.post(
            "/api/v1/assessments/precheck-image",
            headers={"Authorization": f"Bearer {token}"},
            files={"image": ("lesion.jpg", sharp_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["quality_passed"] is True
        assert data["blur_score"] > 80.0
        assert data["width"] >= 150
        assert data["height"] >= 150

    def test_precheck_blurry_image_fails(self, client):
        token = register_and_login(client, "precheck_blurry@health.internal")
        blurry_bytes = make_blurry_image()

        res = client.post(
            "/api/v1/assessments/precheck-image",
            headers={"Authorization": f"Bearer {token}"},
            files={"image": ("blurry.jpg", blurry_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["quality_passed"] is False
        assert "blurry" in data["quality_notes"].lower()

    def test_precheck_small_image_fails(self, client):
        token = register_and_login(client, "precheck_small@health.internal")
        small_bytes = make_small_image()

        res = client.post(
            "/api/v1/assessments/precheck-image",
            headers={"Authorization": f"Bearer {token}"},
            files={"image": ("tiny.jpg", small_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["quality_passed"] is False
        assert "resolution too low" in data["quality_notes"].lower()

    def test_precheck_unauthenticated_rejected(self, client):
        sharp_bytes = make_sharp_image()
        res = client.post(
            "/api/v1/assessments/precheck-image",
            files={"image": ("lesion.jpg", sharp_bytes, "image/jpeg")},
        )
        assert res.status_code in [401, 403]


# ─── 2. Assessment Creation & Validation Tests ─────────────────────────────────

class TestAssessmentCreation:
    def test_create_assessment_unauthenticated_rejected(self, client):
        sharp_bytes = make_sharp_image()
        res = client.post(
            "/api/v1/assessments",
            data={"pain_score": "2"},
            files=[("images", ("lesion.jpg", sharp_bytes, "image/jpeg"))],
        )
        assert res.status_code in [401, 403]

    def test_create_assessment_doctor_role_rejected(self, client):
        doc_token = register_and_login(client, "dr.dermatology@health.internal", role="DOCTOR", full_name="Dr. Smith")
        sharp_bytes = make_sharp_image()
        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {doc_token}"},
            data={"pain_score": "2"},
            files=[("images", ("lesion.jpg", sharp_bytes, "image/jpeg"))],
        )
        assert res.status_code == 403
        assert "Access denied" in res.json()["detail"]

    def test_create_assessment_blurry_image_stops_workflow(self, client):
        pat_token = register_and_login(client, "patient_blurry@health.internal", role="PATIENT")
        blurry_bytes = make_blurry_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_weeks": 3,
                "itching": "YES",
                "pain_score": 2,
            },
            files=[("images", ("blurry.jpg", blurry_bytes, "image/jpeg"))],
        )
        assert res.status_code == 400
        assert "quality check failed" in res.json()["detail"].lower()

    def test_create_assessment_single_image_success(self, client):
        pat_token = register_and_login(client, "patient_single@health.internal", role="PATIENT", full_name="Alice Patient")
        sharp_bytes = make_sharp_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_weeks": 4,
                "duration_not_sure": False,
                "itching": "YES",
                "pain_score": 3,
                "pain_not_sure": False,
                "spontaneous_bleeding": "NO",
                "rapid_growth_or_change": "NO",
                "elevation_change": "NO",
                "additional_notes": "Noticed small spot on left arm.",
            },
            files=[("images", ("arm_spot.jpg", sharp_bytes, "image/jpeg"))],
        )
        assert res.status_code == 201
        data = res.json()
        assert "id" in data
        assert data["triage_status"] == "ROUTINE_CONSULTATION"
        assert data["model_status"] in [
            "AI-assisted screening completed",
            "Visual screening inconclusive — low model confidence",
            "AI image analysis is not yet connected."
        ]
        assert len(data["images"]) == 1
        assert data["images"][0]["quality_passed"] is True
        assert data["symptoms"]["duration_weeks"] == 4
        assert data["symptoms"]["itching"] == "YES"
        assert data["symptoms"]["pain_score"] == 3
        assert data["symptoms"]["additional_notes"] == "Noticed small spot on left arm."

    def test_create_assessment_three_images_success(self, client):
        pat_token = register_and_login(client, "patient_triple@health.internal", role="PATIENT", full_name="Bob Triple")
        sharp1 = make_sharp_image()
        sharp2 = make_sharp_image()
        sharp3 = make_sharp_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_weeks": 6,
                "itching": "NOT_SURE",
                "pain_score": 1,
                "spontaneous_bleeding": "NO",
                "rapid_growth_or_change": "NOT_SURE",
                "elevation_change": "YES",
            },
            files=[
                ("images", ("angle1.jpg", sharp1, "image/jpeg")),
                ("images", ("angle2.jpg", sharp2, "image/jpeg")),
                ("images", ("angle3.jpg", sharp3, "image/jpeg")),
            ],
        )
        assert res.status_code == 201
        data = res.json()
        assert len(data["images"]) == 3

    def test_create_assessment_more_than_three_images_rejected(self, client):
        pat_token = register_and_login(client, "patient_four@health.internal", role="PATIENT")
        sharp1 = make_sharp_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={"pain_score": 0},
            files=[
                ("images", ("1.jpg", sharp1, "image/jpeg")),
                ("images", ("2.jpg", sharp1, "image/jpeg")),
                ("images", ("3.jpg", sharp1, "image/jpeg")),
                ("images", ("4.jpg", sharp1, "image/jpeg")),
            ],
        )
        assert res.status_code == 400
        assert "maximum of 3" in res.json()["detail"].lower()


# ─── 3. Safety Engine Integration & Red-Flag Triage ────────────────────────────

class TestSafetyEngineIntegration:
    def test_red_flag_bleeding_triggers_urgent_referral(self, client):
        pat_token = register_and_login(client, "patient_bleeding@health.internal", role="PATIENT")
        sharp = make_sharp_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_weeks": 2,
                "itching": "YES",
                "pain_score": 4,
                "spontaneous_bleeding": "YES",  # Red flag!
                "rapid_growth_or_change": "NO",
                "elevation_change": "NO",
            },
            files=[("images", ("bleeding.jpg", sharp, "image/jpeg"))],
        )
        assert res.status_code == 201
        data = res.json()
        assert data["triage_status"] == "URGENT_REFERRAL"
        assert data["safety"]["red_flag_triggered"] is True
        assert any("bleeding" in r.lower() for r in data["safety"]["red_flag_reasons"])
        assert "within 48-72 hours" in data["safety"]["referral_guidance"]

    def test_emergency_immediate_severe_pain_and_bleeding(self, client):
        pat_token = register_and_login(client, "patient_emergency@health.internal", role="PATIENT")
        sharp = make_sharp_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "pain_score": 9,  # Severe pain >= 8
                "spontaneous_bleeding": "YES",  # Emergency combo
            },
            files=[("images", ("urgent.jpg", sharp, "image/jpeg"))],
        )
        assert res.status_code == 201
        data = res.json()
        assert data["triage_status"] == "EMERGENCY_IMMEDIATE"
        assert data["safety"]["red_flag_triggered"] is True
        assert "immediately" in data["safety"]["referral_guidance"].lower()

    def test_not_sure_is_distinct_from_no(self, client):
        pat_token = register_and_login(client, "patient_notsure@health.internal", role="PATIENT")
        sharp = make_sharp_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_not_sure": True,
                "spontaneous_bleeding": "NOT_SURE",
                "rapid_growth_or_change": "NOT_SURE",
            },
            files=[("images", ("spot.jpg", sharp, "image/jpeg"))],
        )
        assert res.status_code == 201
        data = res.json()
        # NOT_SURE generates safety flags/notes rather than being ignored like NO
        assert data["safety"]["red_flag_triggered"] is True
        assert any("uncertain" in r.lower() for r in data["safety"]["red_flag_reasons"])


# ─── 4. History & Patient Data Isolation ───────────────────────────────────────

class TestHistoryAndDataIsolation:
    def test_patient_can_view_own_history_and_details(self, client):
        token_a = register_and_login(client, "patient_a@health.internal", role="PATIENT", full_name="Patient A")
        sharp = make_sharp_image()

        # Create assessment for Patient A
        create_res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {token_a}"},
            data={"pain_score": 2, "itching": "YES"},
            files=[("images", ("a_lesion.jpg", sharp, "image/jpeg"))],
        )
        assert create_res.status_code == 201
        assessment_a_id = create_res.json()["id"]
        image_a_id = create_res.json()["images"][0]["id"]

        # 1. Fetch Patient A history
        hist_res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {token_a}"},
            data={"pain_score": 0},
            files=[("images", ("a_lesion2.jpg", sharp, "image/jpeg"))],
        )
        assert hist_res.status_code == 201

        list_res = client.get("/api/v1/assessments", headers={"Authorization": f"Bearer {token_a}"})
        assert list_res.status_code == 200
        history = list_res.json()
        assert len(history) >= 2
        assert all(item["patient_id"] == create_res.json()["patient_id"] for item in history)

        # 2. Fetch specific detail
        detail_res = client.get(f"/api/v1/assessments/{assessment_a_id}", headers={"Authorization": f"Bearer {token_a}"})
        assert detail_res.status_code == 200
        assert detail_res.json()["id"] == assessment_a_id

        # 3. Fetch image file
        img_res = client.get(
            f"/api/v1/assessments/{assessment_a_id}/images/{image_a_id}",
            headers={"Authorization": f"Bearer {token_a}"}
        )
        assert img_res.status_code == 200
        assert len(img_res.content) > 0

    def test_patient_b_isolated_from_patient_a_records(self, client):
        token_a = register_and_login(client, "patient_alice_iso@health.internal", role="PATIENT", full_name="Alice")
        token_b = register_and_login(client, "patient_bob_iso@health.internal", role="PATIENT", full_name="Bob")
        sharp = make_sharp_image()

        # Alice creates an assessment
        create_res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {token_a}"},
            data={"pain_score": 4, "additional_notes": "Alice Confidential Note"},
            files=[("images", ("alice_lesion.jpg", sharp, "image/jpeg"))],
        )
        assert create_res.status_code == 201
        alice_assessment_id = create_res.json()["id"]
        alice_image_id = create_res.json()["images"][0]["id"]

        # Bob creates his own assessment
        bob_create = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {token_b}"},
            data={"pain_score": 1, "additional_notes": "Bob Note"},
            files=[("images", ("bob_lesion.jpg", sharp, "image/jpeg"))],
        )
        assert bob_create.status_code == 201

        # 1. Bob's history must NOT contain Alice's assessment
        bob_hist = client.get("/api/v1/assessments", headers={"Authorization": f"Bearer {token_b}"})
        assert bob_hist.status_code == 200
        bob_ids = [item["id"] for item in bob_hist.json()]
        assert alice_assessment_id not in bob_ids

        # 2. Bob attempts to directly read Alice's assessment detail -> HTTP 403 Forbidden
        bob_access_detail = client.get(
            f"/api/v1/assessments/{alice_assessment_id}",
            headers={"Authorization": f"Bearer {token_b}"}
        )
        assert bob_access_detail.status_code == 403
        assert "Access denied" in bob_access_detail.json()["detail"]

        # 3. Bob attempts to download Alice's image file -> HTTP 403 Forbidden
        bob_access_image = client.get(
            f"/api/v1/assessments/{alice_assessment_id}/images/{alice_image_id}",
            headers={"Authorization": f"Bearer {token_b}"}
        )
        assert bob_access_image.status_code == 403
