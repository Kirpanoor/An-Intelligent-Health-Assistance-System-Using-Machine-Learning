"""
Doctor Review and Referral Workflow Tests — Phase 5A.

Tests:
1. Patient can share own assessment with designated doctor after explicit consent.
2. Patient consent is strictly required (rejects missing or false consent).
3. Patient cannot share another patient's assessment (HTTP 403).
4. Doctor can see assessments explicitly shared with that doctor (queue and detail).
5. Doctor cannot see unshared assessments (HTTP 403).
6. Doctor cannot see or edit another doctor's review request (HTTP 403).
7. Doctor can submit professional clinical review with separated private & patient-visible notes.
8. Patient can retrieve review status and patient-visible notes (private notes not leaked).
9. Original AI prediction remains unchanged after doctor review.
10. Safety-engine result and triage level remain unchanged.
11. Unauthorized access returns HTTP 403.
12. Immutable audit events are recorded for sharing, opening, and reviewing.
"""

import io
import json
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, get_db, seed_demo_doctor
from app.models.user import User, UserRole, DoctorProfile, PatientProfile
from app.models.assessment import SkinAssessment, ModelPrediction
from app.models.clinical import Referral
from app.models.audit import AuditLog
from app.models.consent import Consent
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
    seed_demo_doctor(_test_engine)
    yield
    Base.metadata.drop_all(bind=_test_engine)
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


# ─── Helpers ───────────────────────────────────────────────────────────────────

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


def register_and_login(
    client: TestClient,
    email: str,
    role: str = "PATIENT",
    full_name: str = "Test User",
    verify_doctor: bool = True,
) -> dict:
    reg_payload = {
        "email": email,
        "password": "Password123!",
        "full_name": full_name,
        "role": role,
    }
    if role == "DOCTOR":
        reg_payload["license_number"] = f"LIC-{email[:8]}"
        reg_payload["specialization"] = "Dermatology"
        reg_payload["clinic_name"] = "City Skin Clinic"

    client.post("/api/v1/auth/register", json=reg_payload)
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login_res.status_code == 200
    token_data = login_res.json()

    if role == "DOCTOR" and verify_doctor:
        db = TestingSessionLocal()
        user_rec = db.query(User).filter(User.email == email).first()
        if user_rec and user_rec.doctor_profile:
            user_rec.doctor_profile.is_verified_by_admin = True
            db.commit()
        db.close()

    # Also fetch /me to get profile info
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_data['access_token']}"})
    assert me_res.status_code == 200

    return {
        "token": token_data["access_token"],
        "user_id": token_data["user_id"],
        "email": email,
        "full_name": full_name,
        "role": role,
    }


def create_sample_assessment(client: TestClient, patient_token: str) -> dict:
    sharp = make_sharp_image()
    res = client.post(
        "/api/v1/assessments",
        headers={"Authorization": f"Bearer {patient_token}"},
        data={
            "duration_weeks": 4,
            "itching": "YES",
            "pain_score": 3,
            "spontaneous_bleeding": "NO",
            "rapid_growth_or_change": "YES",
            "elevation_change": "NO",
            "additional_notes": "Lesion on upper arm",
        },
        files=[("images", ("arm_lesion.jpg", sharp, "image/jpeg"))],
    )
    assert res.status_code == 201
    return res.json()


# ─── Tests ─────────────────────────────────────────────────────────────────────

class TestDoctorReviewWorkflow:

    def test_patient_can_share_own_assessment(self, client):
        """1. Patient can share own assessment with a doctor after explicit consent."""
        patient = register_and_login(client, "pat_share1@test.internal", role="PATIENT", full_name="Patient One")
        doctor = register_and_login(client, "doc_share1@test.internal", role="DOCTOR", full_name="Dr. Gregory House")

        assessment = create_sample_assessment(client, patient["token"])

        # Fetch doctors list to get doctor profile id
        doc_list_res = client.get("/api/v1/reviews/doctors", headers={"Authorization": f"Bearer {patient['token']}"})
        assert doc_list_res.status_code == 200
        docs = doc_list_res.json()
        doc_entry = next((d for d in docs if d["user_id"] == doctor["user_id"]), None)
        assert doc_entry is not None

        share_payload = {
            "assessment_id": assessment["id"],
            "doctor_id": doc_entry["id"],
            "patient_consent": True,
            "patient_notes": "Dr. House, please review my lesion.",
        }

        res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {patient['token']}"},
            json=share_payload,
        )
        assert res.status_code == 201
        data = res.json()
        assert data["assessment_id"] == assessment["id"]
        assert data["doctor_id"] == doc_entry["id"]
        assert data["doctor_name"] == "Dr. Gregory House"
        assert data["status"] == "PENDING"
        assert data["patient_consent"] is True
        assert data["patient_notes"] == "Dr. House, please review my lesion."
        assert data["assessment"] is not None

    def test_patient_consent_is_required(self, client):
        """2. Patient consent is strictly required — omitted or False consent is rejected."""
        patient = register_and_login(client, "pat_consent@test.internal", role="PATIENT")
        doctor = register_and_login(client, "doc_consent@test.internal", role="DOCTOR")
        assessment = create_sample_assessment(client, patient["token"])

        # 2a. Reject when patient_consent is completely omitted (cannot default to True)
        omitted_payload = {
            "assessment_id": assessment["id"],
            "doctor_id": doctor["user_id"],
            "patient_notes": "Omitted consent test",
        }
        res_omitted = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {patient['token']}"},
            json=omitted_payload,
        )
        assert res_omitted.status_code == 422, "Missing patient_consent must be rejected by schema validation"

        # 2b. Reject when patient_consent is explicitly False
        false_payload = {
            "assessment_id": assessment["id"],
            "doctor_id": doctor["user_id"],
            "patient_consent": False,
            "patient_notes": "Explicit false consent test",
        }
        res_false = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {patient['token']}"},
            json=false_payload,
        )
        assert res_false.status_code == 400
        assert "consent is required" in res_false.json()["detail"].lower()


    def test_patient_cannot_share_another_patient_assessment(self, client):
        """3. Patient cannot share an assessment belonging to someone else (HTTP 403)."""
        pat_a = register_and_login(client, "pat_a_share@test.internal", role="PATIENT", full_name="Patient A")
        pat_b = register_and_login(client, "pat_b_share@test.internal", role="PATIENT", full_name="Patient B")
        doctor = register_and_login(client, "doc_shared_b@test.internal", role="DOCTOR")

        # Patient A creates assessment
        assessment_a = create_sample_assessment(client, pat_a["token"])

        # Patient B tries to share Patient A's assessment
        share_payload = {
            "assessment_id": assessment_a["id"],
            "doctor_id": doctor["user_id"],
            "patient_consent": True,
        }
        res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat_b['token']}"},
            json=share_payload,
        )
        assert res.status_code == 403
        assert "Access denied" in res.json()["detail"]

    def test_doctor_can_see_explicitly_shared_assessment(self, client):
        """4. Doctor can see an assessment explicitly shared with that doctor."""
        pat = register_and_login(client, "pat_visible@test.internal", role="PATIENT", full_name="John Doe")
        doc = register_and_login(client, "doc_visible@test.internal", role="DOCTOR", full_name="Dr. Allison Cameron")
        assessment = create_sample_assessment(client, pat["token"])

        # Share with Doctor
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat['token']}"},
            json={"assessment_id": assessment["id"], "doctor_id": doc["user_id"], "patient_consent": True},
        )
        assert share_res.status_code == 201
        request_id = share_res.json()["id"]

        # Doctor lists review requests
        doc_list = client.get("/api/v1/doctor/reviews", headers={"Authorization": f"Bearer {doc['token']}"})
        assert doc_list.status_code == 200
        reviews = doc_list.json()
        matching = [r for r in reviews if r["id"] == request_id]
        assert len(matching) == 1
        assert matching[0]["patient_name"] == "John Doe"
        assert matching[0]["status"] == "PENDING"

        # Doctor opens specific review detail
        doc_detail = client.get(f"/api/v1/doctor/reviews/{request_id}", headers={"Authorization": f"Bearer {doc['token']}"})
        assert doc_detail.status_code == 200
        detail = doc_detail.json()
        assert detail["id"] == request_id
        assert detail["assessment_id"] == assessment["id"]
        assert detail["assessment"]["symptoms"]["itching"] == "YES"
        assert len(detail["assessment"]["images"]) > 0
        assert "disclaimer" in detail

    def test_doctor_cannot_see_unshared_assessment(self, client):
        """5. Doctor cannot see an unshared assessment via direct API endpoints (HTTP 403)."""
        pat = register_and_login(client, "pat_unshared@test.internal", role="PATIENT")
        doc = register_and_login(client, "doc_unshared@test.internal", role="DOCTOR")
        assessment = create_sample_assessment(client, pat["token"])
        image_id = assessment["images"][0]["id"]

        # Doctor attempts to access unshared assessment detail -> 403
        res_detail = client.get(
            f"/api/v1/assessments/{assessment['id']}",
            headers={"Authorization": f"Bearer {doc['token']}"},
        )
        assert res_detail.status_code == 403
        assert "not been shared" in res_detail.json()["detail"].lower()

        # Doctor attempts to access unshared image -> 403
        res_img = client.get(
            f"/api/v1/assessments/{assessment['id']}/images/{image_id}",
            headers={"Authorization": f"Bearer {doc['token']}"},
        )
        assert res_img.status_code == 403

    def test_doctor_cannot_see_another_doctor_private_review_request(self, client):
        """6. Doctor cannot see another doctor's private review request (HTTP 403)."""
        pat = register_and_login(client, "pat_isolated@test.internal", role="PATIENT")
        doc_1 = register_and_login(client, "doc_one_iso@test.internal", role="DOCTOR", full_name="Dr. One")
        doc_2 = register_and_login(client, "doc_two_iso@test.internal", role="DOCTOR", full_name="Dr. Two")

        assessment = create_sample_assessment(client, pat["token"])

        # Share strictly with Doctor 1
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat['token']}"},
            json={"assessment_id": assessment["id"], "doctor_id": doc_1["user_id"], "patient_consent": True},
        )
        request_id = share_res.json()["id"]

        # Doctor 2's queue must NOT show this request
        doc_2_list = client.get("/api/v1/doctor/reviews", headers={"Authorization": f"Bearer {doc_2['token']}"})
        assert doc_2_list.status_code == 200
        assert not any(r["id"] == request_id for r in doc_2_list.json())

        # Doctor 2 attempts direct access -> 403
        doc_2_detail = client.get(
            f"/api/v1/doctor/reviews/{request_id}",
            headers={"Authorization": f"Bearer {doc_2['token']}"},
        )
        assert doc_2_detail.status_code == 403

        # Doctor 2 attempts to update Doctor 1's review -> 403
        doc_2_update = client.post(
            f"/api/v1/doctor/reviews/{request_id}",
            headers={"Authorization": f"Bearer {doc_2['token']}"},
            json={"status": "REVIEWED", "professional_notes": "Illegitimate review"},
        )
        assert doc_2_update.status_code == 403

    def test_doctor_can_submit_professional_review(self, client):
        """7. Doctor can submit a professional review with private notes and patient-visible guidance."""
        pat = register_and_login(client, "pat_submit_rev@test.internal", role="PATIENT")
        doc = register_and_login(client, "doc_submit_rev@test.internal", role="DOCTOR", full_name="Dr. Robert Chase")
        assessment = create_sample_assessment(client, pat["token"])

        # Share
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat['token']}"},
            json={"assessment_id": assessment["id"], "doctor_id": doc["user_id"], "patient_consent": True},
        )
        request_id = share_res.json()["id"]

        # Submit review
        review_payload = {
            "status": "FOLLOW_UP_REQUIRED",
            "professional_notes": "INTERNAL ONLY: Highly suspicious for atypical nevus. Dermatoscopy indicated.",
            "patient_visible_notes": "Please schedule an in-person dermatoscopy within 2 weeks. Monitor for pigment changes.",
            "recommended_action": "In-person clinical dermatoscopy biopsy evaluation.",
            "doctor_override_triage": "URGENT_REFERRAL",
        }
        rev_res = client.post(
            f"/api/v1/doctor/reviews/{request_id}",
            headers={"Authorization": f"Bearer {doc['token']}"},
            json=review_payload,
        )
        assert rev_res.status_code == 200
        rev_data = rev_res.json()
        assert rev_data["status"] == "FOLLOW_UP_REQUIRED"
        assert rev_data["professional_notes"] == "INTERNAL ONLY: Highly suspicious for atypical nevus. Dermatoscopy indicated."
        assert rev_data["patient_visible_notes"] == "Please schedule an in-person dermatoscopy within 2 weeks. Monitor for pigment changes."
        assert rev_data["recommended_action"] == "In-person clinical dermatoscopy biopsy evaluation."
        assert rev_data["reviewed_at"] is not None

    def test_patient_can_retrieve_review_status_without_private_notes(self, client):
        """8. Patient can retrieve review status; private doctor notes are NEVER leaked."""
        pat = register_and_login(client, "pat_priv_leak@test.internal", role="PATIENT")
        doc = register_and_login(client, "doc_priv_leak@test.internal", role="DOCTOR", full_name="Dr. Eric Foreman")
        assessment = create_sample_assessment(client, pat["token"])

        # Share
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat['token']}"},
            json={"assessment_id": assessment["id"], "doctor_id": doc["user_id"], "patient_consent": True},
        )
        request_id = share_res.json()["id"]

        # Doctor reviews with sensitive internal notes
        client.post(
            f"/api/v1/doctor/reviews/{request_id}",
            headers={"Authorization": f"Bearer {doc['token']}"},
            json={
                "status": "REVIEWED",
                "professional_notes": "CONFIDENTIAL_CLINICAL_CODE_RED_INTERNAL",
                "patient_visible_notes": "Lesion appears benign. Continue self-monitoring.",
            },
        )

        # Patient reads referral detail
        pat_detail_res = client.get(
            f"/api/v1/reviews/{request_id}",
            headers={"Authorization": f"Bearer {pat['token']}"},
        )
        assert pat_detail_res.status_code == 200
        pat_data = pat_detail_res.json()
        assert pat_data["status"] == "REVIEWED"
        assert pat_data["patient_visible_notes"] == "Lesion appears benign. Continue self-monitoring."
        assert "CONFIDENTIAL_CLINICAL_CODE_RED_INTERNAL" not in json.dumps(pat_data)
        assert "professional_notes" not in pat_data

        # Patient lists requests
        my_reqs = client.get("/api/v1/reviews/my-requests", headers={"Authorization": f"Bearer {pat['token']}"})
        assert my_reqs.status_code == 200
        assert any(r["id"] == request_id for r in my_reqs.json())

    def test_ai_prediction_remains_unchanged_after_doctor_review(self, client):
        """9. AI prediction, confidence, and model version remain strictly unchanged after doctor review."""
        pat = register_and_login(client, "pat_ai_intact@test.internal", role="PATIENT")
        doc = register_and_login(client, "doc_ai_intact@test.internal", role="DOCTOR")
        assessment = create_sample_assessment(client, pat["token"])

        orig_ai_pred = assessment["model_prediction"]
        orig_ai_conf = assessment["calibrated_confidence"]
        orig_ai_version = assessment["model_version"]

        # Share & Review
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat['token']}"},
            json={"assessment_id": assessment["id"], "doctor_id": doc["user_id"], "patient_consent": True},
        )
        request_id = share_res.json()["id"]

        client.post(
            f"/api/v1/doctor/reviews/{request_id}",
            headers={"Authorization": f"Bearer {doc['token']}"},
            json={"status": "REVIEWED", "patient_visible_notes": "Doctor evaluated"},
        )

        # Re-fetch assessment detail
        post_rev_res = client.get(
            f"/api/v1/assessments/{assessment['id']}",
            headers={"Authorization": f"Bearer {pat['token']}"},
        )
        post_data = post_rev_res.json()
        assert post_data["model_prediction"] == orig_ai_pred
        assert post_data["calibrated_confidence"] == orig_ai_conf
        assert post_data["model_version"] == orig_ai_version

    def test_safety_engine_result_remains_unchanged(self, client):
        """10. Original safety-engine triage and red flag results remain intact on SkinAssessment."""
        pat = register_and_login(client, "pat_safety_intact@test.internal", role="PATIENT")
        doc = register_and_login(client, "doc_safety_intact@test.internal", role="DOCTOR")
        sharp = make_sharp_image()

        # Create assessment with red flag
        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {pat['token']}"},
            data={
                "duration_weeks": 2,
                "itching": "YES",
                "pain_score": 8,
                "spontaneous_bleeding": "YES",  # Red flag
            },
            files=[("images", ("bleeding_lesion.jpg", sharp, "image/jpeg"))],
        )
        assert res.status_code == 201
        assessment = res.json()
        orig_triage = assessment["triage_status"]
        assert orig_triage in ["URGENT_REFERRAL", "EMERGENCY_IMMEDIATE"]

        # Share & Review
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat['token']}"},
            json={"assessment_id": assessment["id"], "doctor_id": doc["user_id"], "patient_consent": True},
        )
        request_id = share_res.json()["id"]

        client.post(
            f"/api/v1/doctor/reviews/{request_id}",
            headers={"Authorization": f"Bearer {doc['token']}"},
            json={"status": "REVIEWED", "patient_visible_notes": "Please attend ED"},
        )

        # Verify SkinAssessment triage_status was not overwritten
        recheck = client.get(
            f"/api/v1/assessments/{assessment['id']}",
            headers={"Authorization": f"Bearer {pat['token']}"},
        )
        assert recheck.json()["triage_status"] == orig_triage
        assert recheck.json()["safety"]["red_flag_triggered"] is True

    def test_unauthorized_access_returns_403(self, client):
        """11. Patient cannot access doctor endpoints; Doctor cannot access patient endpoints."""
        pat = register_and_login(client, "pat_unauth@test.internal", role="PATIENT")
        doc = register_and_login(client, "doc_unauth@test.internal", role="DOCTOR")

        # Patient tries doctor queue -> 403
        pat_on_doc = client.get("/api/v1/doctor/reviews", headers={"Authorization": f"Bearer {pat['token']}"})
        assert pat_on_doc.status_code == 403

        # Doctor tries patient share endpoint -> 403
        doc_on_pat_share = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {doc['token']}"},
            json={"assessment_id": "dummy", "doctor_id": "dummy", "patient_consent": True},
        )
        assert doc_on_pat_share.status_code == 403

        # Doctor tries patient my-requests -> 403
        doc_on_pat_reqs = client.get("/api/v1/reviews/my-requests", headers={"Authorization": f"Bearer {doc['token']}"})
        assert doc_on_pat_reqs.status_code == 403

    def test_audit_event_is_recorded(self, client):
        """12. Audit events are recorded for assessment sharing, doctor viewing, and doctor reviewing."""
        pat = register_and_login(client, "pat_audit@test.internal", role="PATIENT")
        doc = register_and_login(client, "doc_audit@test.internal", role="DOCTOR")
        assessment = create_sample_assessment(client, pat["token"])

        # 1. Share
        share_res = client.post(
            "/api/v1/reviews/share",
            headers={"Authorization": f"Bearer {pat['token']}"},
            json={"assessment_id": assessment["id"], "doctor_id": doc["user_id"], "patient_consent": True},
        )
        request_id = share_res.json()["id"]

        # 2. View
        client.get(f"/api/v1/doctor/reviews/{request_id}", headers={"Authorization": f"Bearer {doc['token']}"})

        # 3. Review
        client.post(
            f"/api/v1/doctor/reviews/{request_id}",
            headers={"Authorization": f"Bearer {doc['token']}"},
            json={"status": "REVIEWED", "patient_visible_notes": "Looks stable"},
        )

        # Inspect database audit log table
        db = TestingSessionLocal()
        logs = db.query(AuditLog).filter(AuditLog.resource_id == request_id).all()
        action_types = [log.action_type for log in logs]
        db.close()

        assert "ASSESSMENT_SHARED" in action_types
        assert "DOCTOR_VIEWED_ASSESSMENT" in action_types
        assert "DOCTOR_SUBMITTED_REVIEW" in action_types

    def test_demo_doctor_appears_in_directory(self, client):
        """13. Verified active demo doctors appear in GET /api/v1/reviews/doctors with varied specialties."""
        patient = register_and_login(client, "pat_demo_dir_check@test.internal", role="PATIENT")
        res = client.get("/api/v1/reviews/doctors", headers={"Authorization": f"Bearer {patient['token']}"})
        assert res.status_code == 200
        docs = res.json()
        assert len(docs) >= 3, f"Expected at least 3 seeded clinicians, got {len(docs)}"

        sarah = next((d for d in docs if "Sarah Mitchell" in d["full_name"]), None)
        assert sarah is not None, "Dr. Sarah Mitchell must appear in the clinician directory"
        assert sarah["is_verified"] is True
        assert sarah["specialization"] == "Dermatology & Cutaneous Oncology"
        assert sarah["clinic_name"] == "Metro Dermatology & Skin Surgery Center"

        marcus = next((d for d in docs if "Marcus Vance" in d["full_name"]), None)
        assert marcus is not None, "Dr. Marcus Vance must appear in the clinician directory"
        assert marcus["is_verified"] is True
        assert marcus["specialization"] == "General Dermatology & Dermoscopy"

        elena = next((d for d in docs if "Elena Rostova" in d["full_name"]), None)
        assert elena is not None, "Dr. Elena Rostova must appear in the clinician directory"
        assert elena["is_verified"] is True
        assert elena["specialization"] == "Pediatric & Adolescent Dermatology"

    def test_unverified_and_inactive_doctors_excluded_from_directory(self, client):
        """14. Unverified doctors and inactive doctors are strictly excluded from directory."""
        patient = register_and_login(client, "pat_filter_check@test.internal", role="PATIENT")

        # Register unverified doctor
        unverified_doc = register_and_login(
            client, "unverified_doc@test.internal", role="DOCTOR", full_name="Dr. Unverified Clinician", verify_doctor=False
        )

        # Register inactive doctor
        inactive_doc = register_and_login(
            client, "inactive_doc@test.internal", role="DOCTOR", full_name="Dr. Inactive Clinician", verify_doctor=True
        )
        db = TestingSessionLocal()
        inact_user = db.query(User).filter(User.email == "inactive_doc@test.internal").first()
        inact_user.is_active = False
        db.commit()
        db.close()

        res = client.get("/api/v1/reviews/doctors", headers={"Authorization": f"Bearer {patient['token']}"})
        assert res.status_code == 200
        docs = res.json()
        user_ids = [d["user_id"] for d in docs]
        assert unverified_doc["user_id"] not in user_ids, "Unverified doctor must not appear in directory"
        assert inactive_doc["user_id"] not in user_ids, "Inactive doctor must not appear in directory"

    def test_all_demo_doctors_can_login_and_access_portal(self, client):
        """15. All seeded demo clinicians can authenticate with Password123! and query review queue."""
        demo_emails = [
            ("demo.doctor@health.internal", "Dr. Sarah Mitchell, MD [DEMO]"),
            ("demo.marcus@health.internal", "Dr. Marcus Vance, MD [DEMO]"),
            ("demo.elena@health.internal", "Dr. Elena Rostova, MD [DEMO]"),
        ]
        for email, full_name in demo_emails:
            login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
            assert login_res.status_code == 200, f"Demo login failed for {email}: {login_res.text}"
            token_data = login_res.json()
            assert token_data["role"] == "DOCTOR"
            assert token_data["full_name"] == full_name
            assert "access_token" in token_data

            # Access doctor review queue
            queue_res = client.get(
                "/api/v1/doctor/reviews",
                headers={"Authorization": f"Bearer {token_data['access_token']}"}
            )
            assert queue_res.status_code == 200, f"Queue access failed for {email}: {queue_res.text}"
            assert isinstance(queue_res.json(), list)


