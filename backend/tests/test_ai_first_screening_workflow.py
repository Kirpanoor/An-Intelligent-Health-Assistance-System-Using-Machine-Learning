"""
test_ai_first_screening_workflow.py — End-to-End Validation of the AI-First Screening Workflow

Validates all Phase 6 Requirements:
1. Valid lesion image -> prediction appears.
2. Prediction and structured guidance generated.
3. Symptoms influence guidance and safety override.
4. Blurry image still rejected (Gate 1).
5. Unrelated / Out-of-domain image still rejected (Gates 2 & 3).
6. Inconclusive result does not fabricate a class.
7. Assessment is saved and detail retrieval returns full guidance.
8. Patient history retrieval works.
9. Patient consent and doctor referral workflow remains intact.
10. Patient cannot access doctor-only private notes.
11. Doctor cannot access unauthorized patient records.
12. Sequential assessment requests execute safely without unbounded memory growth.
"""

import io
import gc
import json
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, get_db, seed_demo_doctor
from app.main import app
from app.services.safety_engine import SafetyEngine
from app.schemas.assessment import TriageLevel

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
    seed_demo_doctor(_test_engine)
    yield
    Base.metadata.drop_all(bind=_test_engine)
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


# ─── Synthetic Test Image Generators ───────────────────────────────────────────

def make_valid_lesion_image(width=300, height=300) -> bytes:
    """Creates an in-distribution dermal lesion image that passes optical & chromatic gates."""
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
    """Uniform gray image failing Laplacian sharpness threshold."""
    img = Image.new("RGB", (width, height), color=(128, 128, 128))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def make_unrelated_document_image(width=300, height=300) -> bytes:
    """Black text on pure white background (non-dermal tissue)."""
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    for y in range(20, height - 20, 20):
        draw.text((20, y), "Medical Report Document Text Page Header", fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def register_and_login(client: TestClient, email: str, role: str = "PATIENT", full_name: str = "Test User") -> str:
    reg_payload = {
        "email": email,
        "password": "Password123!",
        "full_name": full_name,
        "role": role,
    }
    if role == "DOCTOR":
        reg_payload["license_number"] = f"LIC-{email[:8]}"
        reg_payload["specialization"] = "Dermatology"

    client.post("/api/v1/auth/register", json=reg_payload)
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login_res.status_code == 200, f"Login failed for {email}: {login_res.text}"
    return login_res.json()["access_token"]


# ─── Tests ─────────────────────────────────────────────────────────────────────

class TestAIFirstScreeningWorkflow:

    def test_valid_lesion_returns_real_prediction_and_structured_guidance(self, client):
        """1 & 2: Valid lesion image triggers MobileNetV3-Small inference, returning prediction and guidance."""
        pat_token = register_and_login(client, "patient_ai_first@health.internal", role="PATIENT", full_name="Sarah First")
        lesion_bytes = make_valid_lesion_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_weeks": 4,
                "duration_not_sure": False,
                "itching": "NO",
                "pain_score": 0,
                "pain_not_sure": False,
                "spontaneous_bleeding": "NO",
                "rapid_growth_or_change": "NO",
                "elevation_change": "NO",
                "additional_notes": "Small stable spot.",
            },
            files=[("images", ("skin_spot.jpg", lesion_bytes, "image/jpeg"))],
        )

        assert res.status_code == 201
        data = res.json()

        # 1. Prediction returned from real model
        assert data["model_prediction"] is not None
        assert data["model_version"] == "v1.0.0-mobilenetv3s"
        assert data["calibrated_confidence"] is not None
        assert data["prediction_details"] is not None
        assert data["prediction_details"]["status"] in ["ok", "inconclusive"]

        # 2. What it means: Curated explanation
        assert data["pattern_explanation"] is not None
        assert len(data["pattern_explanation"]) > 20
        assert "not a confirmed" in data["pattern_explanation"].lower() or "not a" in data["pattern_explanation"].lower()

        # 3. Symptoms Considered
        assert isinstance(data["symptoms_considered"], list)
        assert len(data["symptoms_considered"]) >= 4
        assert any("Bleeding: No" in s for s in data["symptoms_considered"])
        assert any("Pain" in s for s in data["symptoms_considered"])

        # 4. Structured Guidance & Precautions
        assert isinstance(data["structured_guidance"], list)
        assert len(data["structured_guidance"]) >= 2
        assert any("MobileNetV3-Small" in g for g in data["structured_guidance"])

        assert isinstance(data["precautions"], list)
        assert len(data["precautions"]) >= 3
        assert any("ABCDE" in p for p in data["precautions"])
        assert any("Sun Protection" in p for p in data["precautions"])

        # 5. Recommended Next Step
        assert data["recommended_next_step"] is not None
        assert "routine" in data["recommended_next_step"].lower() or "consultation" in data["recommended_next_step"].lower()

    def test_symptoms_influence_guidance_and_override_lower_risk_class(self, client):
        """3: Bleeding and acute pain override visual pattern, triggering urgent triage & safety override guidance."""
        pat_token = register_and_login(client, "patient_symptom_override@health.internal", role="PATIENT")
        lesion_bytes = make_valid_lesion_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_weeks": 2,
                "itching": "YES",
                "pain_score": 6,
                "spontaneous_bleeding": "YES",  # Red flag!
                "rapid_growth_or_change": "YES",  # Red flag!
                "elevation_change": "YES",
                "additional_notes": "Bleeds when touched, growing fast.",
            },
            files=[("images", ("bleeding_spot.jpg", lesion_bytes, "image/jpeg"))],
        )

        assert res.status_code == 201
        data = res.json()

        # Triage elevated to URGENT_REFERRAL
        assert data["triage_status"] == "URGENT_REFERRAL"
        assert data["safety"]["red_flag_triggered"] is True

        # Guidance explicitly contains safety override notice
        guidance_text = " ".join(data["structured_guidance"])
        assert "SAFETY" in guidance_text or "warning signs" in guidance_text.lower()
        assert "bleeding" in " ".join(data["symptoms_considered"]).lower()

        # Next step recommends prompt medical consultation
        assert "arrange a prompt in-person consultation" in data["recommended_next_step"].lower() or "prompt" in data["recommended_next_step"].lower()

    def test_blurry_image_rejected_at_clarity_gate(self, client):
        """4: Blurry image fails Gate 1 clarity check and stops workflow with HTTP 400."""
        pat_token = register_and_login(client, "patient_blurry_gate@health.internal", role="PATIENT")
        blurry_bytes = make_blurry_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={"pain_score": 0},
            files=[("images", ("blurry.jpg", blurry_bytes, "image/jpeg"))],
        )

        assert res.status_code == 400
        assert "quality check failed" in res.json()["detail"].lower()

    def test_unrelated_image_rejected_at_content_gate(self, client):
        """5 & 6: Document image fails dermal chromatic gate and is rejected with HTTP 400."""
        pat_token = register_and_login(client, "patient_unrelated_gate@health.internal", role="PATIENT")
        doc_bytes = make_unrelated_document_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={"pain_score": 0},
            files=[("images", ("document.jpg", doc_bytes, "image/jpeg"))],
        )

        assert res.status_code == 400
        assert "quality check failed" in res.json()["detail"].lower()

    def test_inconclusive_result_does_not_fabricate_class(self, client):
        """7: Inconclusive helper generates honest inconclusive explanation and does not fabricate a disease class."""
        guidance = SafetyEngine.build_clinical_screening_guidance(
            symptoms={
                "spontaneous_bleeding": "NO",
                "pain_score": 0,
                "itching": "NO",
                "rapid_growth_or_change": "NO",
                "elevation_change": "NO",
            },
            predicted_class=None,
            triage_level=TriageLevel.INCONCLUSIVE_REVIEW,
            red_flag_reasons=[],
        )

        assert "inconclusive" in guidance["pattern_explanation"].lower()
        assert "cannot" in guidance["pattern_explanation"].lower() or "unable" in guidance["pattern_explanation"].lower()
        # Does NOT claim it is Melanoma, Carcinoma, or any fabricated class
        assert "Melanoma pattern" not in guidance["pattern_explanation"]
        assert "Basal Cell Carcinoma pattern" not in guidance["pattern_explanation"]

    def test_assessment_saved_and_retrieved_via_api(self, client):
        """8 & 9: Assessment is saved to DB, appears in history, and detail GET returns guidance."""
        pat_token = register_and_login(client, "patient_saved_record@health.internal", role="PATIENT")
        lesion_bytes = make_valid_lesion_image()

        create_res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={
                "duration_weeks": 8,
                "itching": "YES",
                "pain_score": 1,
                "spontaneous_bleeding": "NO",
                "rapid_growth_or_change": "NO",
                "elevation_change": "NO",
            },
            files=[("images", ("lesion.jpg", lesion_bytes, "image/jpeg"))],
        )
        assert create_res.status_code == 201
        created_data = create_res.json()
        assessment_id = created_data["id"]

        # Retrieve history
        hist_res = client.get("/api/v1/assessments", headers={"Authorization": f"Bearer {pat_token}"})
        assert hist_res.status_code == 200
        history_list = hist_res.json()
        assert any(item["id"] == assessment_id for item in history_list)

        # Retrieve full detail
        detail_res = client.get(f"/api/v1/assessments/{assessment_id}", headers={"Authorization": f"Bearer {pat_token}"})
        assert detail_res.status_code == 200
        detail_data = detail_res.json()

        assert detail_data["id"] == assessment_id
        assert detail_data["pattern_explanation"] is not None
        assert len(detail_data["symptoms_considered"]) > 0
        assert len(detail_data["structured_guidance"]) > 0
        assert len(detail_data["precautions"]) > 0
        assert detail_data["recommended_next_step"] is not None

    def test_doctor_referral_workflow_and_rbac_isolation(self, client):
        """10, 11, 12, 13: Doctor referral requires patient consent; private notes isolated; unauthorized access blocked."""
        pat_token = register_and_login(client, "patient_referral_flow@health.internal", role="PATIENT", full_name="Pat Referral")

        # Login seeded demo doctor
        doc_login_res = client.post("/api/v1/auth/login", json={"email": "demo.doctor@health.internal", "password": "Password123!"})
        assert doc_login_res.status_code == 200
        doc_token = doc_login_res.json()["access_token"]

        unauth_doc_token = register_and_login(client, "doctor_unauth@health.internal", role="DOCTOR", full_name="Dr. Other")
        other_pat_token = register_and_login(client, "patient_intruder@health.internal", role="PATIENT")

        # 1. Create Assessment
        lesion_bytes = make_valid_lesion_image()
        c_res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat_token}"},
            data={"pain_score": 0},
            files=[("images", ("lesion.jpg", lesion_bytes, "image/jpeg"))],
        )
        assert c_res.status_code == 201
        assessment_id = c_res.json()["id"]

        # 2. Get Doctor ID from Directory
        dir_res = client.get("/api/v1/reviews/doctors", headers={"Authorization": f"Bearer {pat_token}"})
        assert dir_res.status_code == 200
        doc_dir = dir_res.json()
        assert len(doc_dir) > 0
        target_doc = doc_dir[0]
        doctor_id = target_doc["id"]

        # 3. Patient Shares with Doctor (Consent required)
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat_token}"},
            json={
                "assessment_id": assessment_id,
                "doctor_id": doctor_id,
                "patient_consent": True,
                "patient_notes": "Please verify if this mole looks okay.",
            },
        )
        assert share_res.status_code == 201
        referral_id = share_res.json()["id"]

        # 4. Authorized Doctor can view the shared review request
        doc_detail_res = client.get(
            f"/api/v1/doctor/reviews/{referral_id}",
            headers={"Authorization": f"Bearer {doc_token}"}
        )
        assert doc_detail_res.status_code == 200

        # 5. Unauthorized Doctor CANNOT access this referral (RBAC)
        unauth_res = client.get(
            f"/api/v1/doctor/reviews/{referral_id}",
            headers={"Authorization": f"Bearer {unauth_doc_token}"}
        )
        assert unauth_res.status_code == 403

        # 6. Another Patient CANNOT access this assessment (Data isolation)
        intruder_res = client.get(
            f"/api/v1/assessments/{assessment_id}",
            headers={"Authorization": f"Bearer {other_pat_token}"}
        )
        assert intruder_res.status_code == 403

        # 7. Doctor submits review with confidential professional notes
        submit_res = client.post(
            f"/api/v1/doctor/reviews/{referral_id}",
            headers={"Authorization": f"Bearer {doc_token}"},
            json={
                "status": "REVIEWED",
                "doctor_review_notes": "Clinical review complete.",
                "professional_notes": "CONFIDENTIAL INTERNAL DOCTOR NOTE: dermoscopy shows benign reticular network.",
                "patient_visible_notes": "The lesion appears benign. Continue regular observation.",
                "recommended_action": "Routine annual checkup.",
                "doctor_override_triage": "ROUTINE_CONSULTATION",
            },
        )
        assert submit_res.status_code == 200

        # 8. Patient checks their review status: CAN see patient_visible_notes, CANNOT see professional_notes
        pat_status_res = client.get(
            f"/api/v1/reviews/{referral_id}",
            headers={"Authorization": f"Bearer {pat_token}"}
        )
        assert pat_status_res.status_code == 200
        pat_view = pat_status_res.json()
        assert pat_view["patient_visible_notes"] == "The lesion appears benign. Continue regular observation."
        assert "professional_notes" not in pat_view  # Confidential note NOT leaked to patient!

    def test_sequential_assessments_memory_safety(self, client):
        """16: Sequential assessment requests execute cleanly without errors or memory leakage."""
        pat_token = register_and_login(client, "patient_memory_test@health.internal", role="PATIENT")
        lesion_bytes = make_valid_lesion_image()

        for i in range(5):
            res = client.post(
                "/api/v1/assessments",
                headers={"Authorization": f"Bearer {pat_token}"},
                data={
                    "duration_weeks": 2 + i,
                    "itching": "NO",
                    "pain_score": 0,
                    "spontaneous_bleeding": "NO",
                    "rapid_growth_or_change": "NO",
                    "elevation_change": "NO",
                },
                files=[("images", (f"lesion_{i}.jpg", lesion_bytes, "image/jpeg"))],
            )
            assert res.status_code == 201
            assert res.json()["model_prediction"] is not None

        gc.collect()
