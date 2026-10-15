"""
test_ml_integration.py — Focused ML Model Integration Tests

Validates:
1. Loading the real saved model (best_model.pt) with MobileNetV3-Small architecture.
2. Running real CPU inference on a known test image.
3. Expected six-class output and probability distribution.
4. Result schema verification (non-diagnostic pattern format, disclaimer).
5. Missing-model handling (explicit model_unavailable state, no fabricated result).
6. Inference failure handling (corrupted image bytes, status="error").
7. Assessment submission → real inference integration (persisted ModelPrediction, API response).
8. Patient authorization and strict data isolation.
9. Safety engine independence (symptom red flags override ML presentation).
"""

import io
import json
from pathlib import Path
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, get_db
from app.main import app
from app.models.assessment import SkinAssessment, ModelVersion, ModelPrediction
from app.services.ml_service import MLService, CLASS_LABELS
import ml.src.inference as inf_module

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


def register_and_login(client: TestClient, email: str, role: str = "PATIENT") -> str:
    reg_payload = {
        "email": email,
        "password": "Password123!",
        "full_name": f"User {email.split('@')[0]}",
        "role": role,
    }
    client.post("/api/v1/auth/register", json=reg_payload)
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login_res.status_code == 200
    return login_res.json()["access_token"]


# ─── 1. Loading Saved Model ────────────────────────────────────────────────────

def test_loading_saved_model():
    """Verify saved checkpoint best_model.pt loads into MobileNetV3-Small architecture."""
    model, meta = inf_module._load_model()
    assert model is not None, "best_model.pt failed to load"
    assert meta is not None
    assert meta.get("arch") == "mobilenet_v3_small"
    assert meta.get("num_classes") == 6
    assert meta.get("model_version") == "v1.0.0-mobilenetv3s"


# ─── 2. Real Inference on Known Test Image ─────────────────────────────────────

def test_real_inference_on_known_test_image():
    """Run real model inference on a known image source."""
    repo_root = Path(__file__).resolve().parents[2]
    known_img_path = repo_root / "ml" / "data" / "raw" / "pad-ufes-20" / "imgs_part_1" / "PAT_100_393_595.png"

    if known_img_path.exists():
        result = MLService.run_inference(str(known_img_path))
    else:
        # Fallback to valid synthesized lesion photo
        result = MLService.run_inference(make_sharp_image())

    assert result.status == "ok"
    assert result.predicted_class in ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]
    assert result.predicted_label is not None
    assert result.confidence is not None
    assert 0.0 <= result.confidence <= 1.0
    assert result.model_version == "v1.0.0-mobilenetv3s"


# ─── 3. Expected Six-Class Output ──────────────────────────────────────────────

def test_expected_six_class_output():
    """Verify output has exactly 6 PAD-UFES-20 classes and valid probability distribution."""
    img_bytes = make_sharp_image()
    result = MLService.run_inference(img_bytes)

    assert result.status == "ok"
    probs = result.class_probabilities
    assert len(probs) == 6
    for cls_name in ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]:
        assert cls_name in probs
        assert 0.0 <= probs[cls_name] <= 1.0

    prob_sum = sum(probs.values())
    assert 0.98 <= prob_sum <= 1.02, f"Probabilities should sum to ~1.0, got {prob_sum}"


# ─── 4. Result Schema Validation ───────────────────────────────────────────────

def test_result_schema():
    """Verify inference result adheres to schema without disease claims."""
    img_bytes = make_sharp_image()
    result = MLService.run_inference(img_bytes)

    assert hasattr(result, "status")
    assert hasattr(result, "predicted_class")
    assert hasattr(result, "predicted_label")
    assert hasattr(result, "confidence")
    assert hasattr(result, "class_probabilities")
    assert hasattr(result, "model_version")
    assert hasattr(result, "disclaimer")

    # Non-diagnostic phrasing
    assert "NOT a medical diagnosis" in result.disclaimer
    if result.predicted_label:
        assert "pattern" in result.predicted_label.lower()


# ─── 5. Missing Model Handling ─────────────────────────────────────────────────

def test_missing_model_handling(monkeypatch):
    """Verify graceful abstention when model checkpoint file is missing."""
    fake_path = Path("ml/models/saved/nonexistent_best_model.pt")
    monkeypatch.setattr(inf_module, "CHECKPOINT_PATH", fake_path)
    inf_module._reload_model()

    result = inf_module.predict(make_sharp_image())
    assert result.status == "model_unavailable"
    assert result.predicted_class is None
    assert result.confidence is None
    assert result.error_message is not None
    assert "not found" in result.error_message.lower()

    # Reset cache and restore
    inf_module._reload_model()


# ─── 6. Inference Failure Handling ─────────────────────────────────────────────

def test_inference_failure_handling():
    """Verify invalid or corrupted input produces status='error' without raising or fabricating."""
    corrupt_bytes = b"CORRUPTED_NON_IMAGE_DATA_12345"
    result = MLService.run_inference(corrupt_bytes)

    assert result.status == "error"
    assert result.predicted_class is None
    assert result.confidence is None
    assert result.error_message is not None
    assert "Preprocessing failed" in result.error_message


# ─── 7. Assessment -> Real Inference Integration ───────────────────────────────

def test_assessment_to_real_inference_integration(client):
    """End-to-end integration: submit assessment -> run inference -> persist -> read back."""
    token = register_and_login(client, "ml_patient_integration@health.internal")
    sharp_bytes = make_sharp_image()

    create_res = client.post(
        "/api/v1/assessments",
        headers={"Authorization": f"Bearer {token}"},
        data={
            "duration_weeks": 3,
            "duration_not_sure": False,
            "itching": "NO",
            "pain_score": 0,
            "pain_not_sure": False,
            "spontaneous_bleeding": "NO",
            "rapid_growth_or_change": "NO",
            "elevation_change": "NO",
            "additional_notes": "Mild spot for checkup.",
        },
        files=[("images", ("lesion.jpg", sharp_bytes, "image/jpeg"))],
    )
    assert create_res.status_code == 201
    created_data = create_res.json()

    assessment_id = created_data["id"]
    assert created_data["model_status"] == "AI-assisted screening completed"
    assert created_data["model_prediction"] is not None
    assert created_data["calibrated_confidence"] is not None
    assert created_data["model_version"] == "v1.0.0-mobilenetv3s"
    assert created_data["prediction_details"] is not None
    assert created_data["prediction_details"]["status"] == "ok"

    # Verify detail retrieval
    detail_res = client.get(
        f"/api/v1/assessments/{assessment_id}",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert detail_res.status_code == 200
    detail_data = detail_res.json()
    assert detail_data["model_prediction"] == created_data["model_prediction"]
    assert detail_data["calibrated_confidence"] == created_data["calibrated_confidence"]
    assert detail_data["model_version"] == "v1.0.0-mobilenetv3s"

    # Verify history retrieval
    hist_res = client.get(
        "/api/v1/assessments",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert hist_res.status_code == 200
    hist_items = hist_res.json()
    matched = [h for h in hist_items if h["id"] == assessment_id]
    assert len(matched) == 1
    assert matched[0]["model_prediction"] is not None
    assert matched[0]["calibrated_confidence"] is not None


# ─── 8. Patient Authorization & Data Isolation ─────────────────────────────────

def test_patient_authorization_and_isolation(client):
    """Ensure strict isolation: Patient B cannot view Patient A's assessment or images."""
    token_a = register_and_login(client, "isolated_patient_a@health.internal")
    token_b = register_and_login(client, "isolated_patient_b@health.internal")
    sharp_bytes = make_sharp_image()

    res_a = client.post(
        "/api/v1/assessments",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"pain_score": 1},
        files=[("images", ("lesion.jpg", sharp_bytes, "image/jpeg"))],
    )
    assert res_a.status_code == 201
    a_id = res_a.json()["id"]
    a_img_id = res_a.json()["images"][0]["id"]

    # Patient B denied access to Patient A's assessment detail
    denied_detail = client.get(
        f"/api/v1/assessments/{a_id}",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert denied_detail.status_code == 403

    # Patient B denied access to Patient A's image
    denied_img = client.get(
        f"/api/v1/assessments/{a_id}/images/{a_img_id}",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert denied_img.status_code == 403


# ─── 9. Safety Engine Remains Independent & Prioritized ────────────────────────

def test_safety_engine_independence_and_priority(client):
    """
    Even when ML model predicts a benign pattern with high confidence,
    symptom red flags (spontaneous bleeding) MUST trigger URGENT_REFERRAL.
    """
    token = register_and_login(client, "safety_priority_patient@health.internal")
    sharp_bytes = make_sharp_image()

    res = client.post(
        "/api/v1/assessments",
        headers={"Authorization": f"Bearer {token}"},
        data={
            "duration_weeks": 2,
            "itching": "YES",
            "pain_score": 4,
            "spontaneous_bleeding": "YES",  # Red flag!
            "rapid_growth_or_change": "NO",
            "elevation_change": "NO",
        },
        files=[("images", ("bleeding_lesion.jpg", sharp_bytes, "image/jpeg"))],
    )
    assert res.status_code == 201
    data = res.json()

    # Safety engine override
    assert data["triage_status"] == "URGENT_REFERRAL"
    assert data["safety"]["red_flag_triggered"] is True
    assert any("bleeding" in r.lower() for r in data["safety"]["red_flag_reasons"])
    # ML inference still ran and was recorded
    assert data["model_prediction"] is not None
    assert data["calibrated_confidence"] is not None
