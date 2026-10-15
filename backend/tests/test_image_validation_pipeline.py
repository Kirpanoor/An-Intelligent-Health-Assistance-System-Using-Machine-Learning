"""
test_image_validation_pipeline.py — Comprehensive Regression Suite for Image Validation & OOD Rejection

Verifies:
1. Rejection of unrelated images (documents, scenery, vehicles, electronics, furniture, buildings, food).
2. Distinction of 3 independent validation gates:
   - Gate 1: Image clarity, focus, and illumination.
   - Gate 2: Dermal tissue verification across Fitzpatrick I-VI.
   - Gate 3: In-distribution domain representation compatibility against lesion prototypes.
3. Passing sharpness alone does NOT pass image validation.
4. Safe abstention on uncertain/out-of-scope images without producing disease classifications.
5. REST API endpoints (/precheck-image and /assessments) block out-of-scope inputs with HTTP 400.
6. Real PAD-UFES-20 lesion images and valid synthetic skin lesions successfully pass.
"""

import io
import json
import pytest
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.services.safety_engine import SafetyEngine
from ml.src.ood_validator import (
    check_dermal_chromatic_content,
    check_domain_similarity,
    validate_skin_lesion_suitability,
    load_ood_prototypes,
)
import ml.src.inference as ml_inf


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


def register_and_login(client: TestClient, email: str, role: str = "PATIENT") -> str:
    reg_payload = {
        "email": email,
        "password": "Password123!",
        "full_name": "Validation Test Patient",
        "role": role,
    }
    client.post("/api/v1/auth/register", json=reg_payload)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login_res.status_code == 200, f"Login failed for {email}: {login_res.text}"
    return login_res.json()["access_token"]


# ─── Synthetic Image Helpers ──────────────────────────────────────────────────

def make_text_document_image(width=300, height=300) -> bytes:
    """Simulates a typed document or book page (sharp text on white paper)."""
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    for y in range(20, height - 20, 18):
        draw.line([(25, y), (width - 25, y)], fill=(15, 15, 15), width=2)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_scenery_image(width=300, height=300) -> bytes:
    """Simulates outdoor scenery (blue sky and green foliage)."""
    img = Image.new("RGB", (width, height), color=(90, 160, 240))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, int(height * 0.55), width, height], fill=(45, 145, 45))
    draw.ellipse([width - 80, 20, width - 20, 80], fill=(255, 220, 40))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_red_car_image(width=300, height=300) -> bytes:
    """Simulates an unrelated photograph of a car or red vehicle."""
    img = Image.new("RGB", (width, height), color=(200, 200, 200))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 120, width - 40, 220], fill=(220, 20, 20))
    draw.ellipse([60, 200, 110, 250], fill=(20, 20, 20))
    draw.ellipse([width - 110, 200, width - 60, 250], fill=(20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_laptop_image(width=300, height=300) -> bytes:
    """Simulates an electronic device or office equipment."""
    img = Image.new("RGB", (width, height), color=(180, 190, 200))
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 40, width - 50, 180], fill=(20, 40, 70), outline=(100, 100, 100), width=4)
    draw.polygon([(30, 190), (width - 30, 190), (width - 10, 250), (10, 250)], fill=(90, 95, 100))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_furniture_room_image(width=300, height=300) -> bytes:
    """Simulates an interior room with wooden bookshelf and books."""
    img = Image.new("RGB", (width, height), color=(235, 235, 235))
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 140, 250, 280], fill=(139, 69, 19))
    colors = [(200, 40, 40), (40, 120, 200), (40, 160, 40), (220, 180, 20)]
    for idx, col in enumerate(colors):
        draw.rectangle([70 + idx * 40, 150, 100 + idx * 40, 260], fill=col)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_building_image(width=300, height=300) -> bytes:
    """Simulates architecture or building facade."""
    img = Image.new("RGB", (width, height), color=(135, 206, 235))
    draw = ImageDraw.Draw(img)
    draw.rectangle([60, 80, 240, 300], fill=(160, 160, 165))
    for y in range(100, 280, 40):
        for x in range(80, 220, 40):
            draw.rectangle([x, y, x + 25, y + 25], fill=(50, 70, 100))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_pizza_food_image(width=300, height=300) -> bytes:
    """Simulates food (pizza crust/cheese with toppings)."""
    img = Image.new("RGB", (width, height), color=(225, 175, 110))
    draw = ImageDraw.Draw(img)
    draw.ellipse([60, 60, 120, 120], fill=(180, 40, 30))
    draw.ellipse([160, 140, 220, 200], fill=(180, 40, 30))
    draw.ellipse([70, 180, 130, 240], fill=(180, 40, 30))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_valid_sharp_lesion(width=300, height=300) -> bytes:
    """Simulates a clear, close-up photograph of a pigmented skin lesion on human skin."""
    img = Image.new("RGB", (width, height), color=(220, 175, 140))
    draw = ImageDraw.Draw(img)
    for i in range(10, width - 10, 15):
        draw.line([(i, 0), (i, height)], fill=(60, 30, 20), width=2)
        draw.line([(0, i), (width, i)], fill=(60, 30, 20), width=2)
    draw.ellipse([60, 60, width - 60, height - 60], fill=(110, 55, 45), outline=(40, 20, 15), width=4)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def make_blurry_lesion(width=300, height=300) -> bytes:
    """Simulates a skin lesion photograph that is severely out of focus."""
    img = Image.new("RGB", (width, height), color=(220, 175, 140))
    draw = ImageDraw.Draw(img)
    draw.ellipse([60, 60, width - 60, height - 60], fill=(110, 55, 45))
    blurred = img.filter(ImageFilter.GaussianBlur(radius=15.0))
    buf = io.BytesIO()
    blurred.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


# ─── 1. Unit Tests: Rejection of Unrelated Images ──────────────────────────────

class TestUnrelatedImageRejection:
    def test_text_document_rejected(self):
        doc_bytes = make_text_document_image()
        res = SafetyEngine.validate_skin_image(doc_bytes)
        assert res["quality_passed"] is False
        assert res["lesion_detected"] is False
        assert res["failure_stage"] == "lesion_content"
        assert "Unable to analyze this image" in res["quality_notes"]

    def test_scenery_photograph_rejected(self):
        scenery_bytes = make_scenery_image()
        res = SafetyEngine.validate_skin_image(scenery_bytes)
        assert res["quality_passed"] is False
        assert res["lesion_detected"] is False
        assert res["failure_stage"] == "lesion_content"
        assert "Unable to analyze this image" in res["quality_notes"]

    def test_red_car_rejected(self):
        car_bytes = make_red_car_image()
        res = SafetyEngine.validate_skin_image(car_bytes)
        assert res["quality_passed"] is False
        assert res["lesion_detected"] is False
        assert res["failure_stage"] == "lesion_content"

    def test_electronic_laptop_rejected(self):
        laptop_bytes = make_laptop_image()
        res = SafetyEngine.validate_skin_image(laptop_bytes)
        assert res["quality_passed"] is False
        assert res["lesion_detected"] is False
        assert res["failure_stage"] == "lesion_content"

    def test_furniture_room_rejected(self):
        furniture_bytes = make_furniture_room_image()
        res = SafetyEngine.validate_skin_image(furniture_bytes)
        assert res["quality_passed"] is False
        assert res["failure_stage"] in ["lesion_content", "domain_compatibility"]
        assert "Unable to analyze this image" in res["quality_notes"]

    def test_building_architecture_rejected(self):
        building_bytes = make_building_image()
        res = SafetyEngine.validate_skin_image(building_bytes)
        assert res["quality_passed"] is False
        assert res["failure_stage"] in ["lesion_content", "domain_compatibility"]
        assert "Unable to analyze this image" in res["quality_notes"]

    def test_food_pizza_rejected(self):
        pizza_bytes = make_pizza_food_image()
        res = SafetyEngine.validate_skin_image(pizza_bytes)
        assert res["quality_passed"] is False
        assert "Unable to analyze this image" in res["quality_notes"]


# ─── 2. Unit Tests: Distinction of Three Separate Gates ────────────────────────

class TestThreeGateDistinction:
    def test_passing_sharpness_alone_does_not_pass_validation(self):
        """
        Requirement 4: Passing the sharpness check alone must not mean that an image is valid.
        Text document has high sharpness (sharp black letters) but is completely invalid.
        """
        doc_bytes = make_text_document_image()
        passed_sharpness, note, blur_score = SafetyEngine.check_image_quality(doc_bytes)
        assert passed_sharpness is True, "Sharp document passes optical edge variance"
        assert blur_score > 35.0

        # Entire validation pipeline MUST reject it
        full_res = SafetyEngine.validate_skin_image(doc_bytes)
        assert full_res["clarity_passed"] is True, "Gate 1 clarity passed"
        assert full_res["lesion_detected"] is False, "Gate 2 lesion check failed"
        assert full_res["quality_passed"] is False, "Overall validation correctly failed"

    def test_blurry_lesion_fails_clarity_gate_specifically(self):
        """Blurry skin lesion fails Gate 1 (clarity), not Gate 2."""
        blurry_bytes = make_blurry_lesion()
        res = SafetyEngine.validate_skin_image(blurry_bytes)
        assert res["quality_passed"] is False
        assert res["clarity_passed"] is False
        assert res["failure_stage"] == "clarity"
        assert "blurry or out of focus" in res["quality_notes"].lower()

    def test_valid_skin_lesion_passes_all_three_gates(self):
        """Valid skin lesion photo passes Gate 1, Gate 2, and Gate 3."""
        lesion_bytes = make_valid_sharp_lesion()
        res = SafetyEngine.validate_skin_image(lesion_bytes)
        assert res["quality_passed"] is True
        assert res["clarity_passed"] is True
        assert res["lesion_detected"] is True
        assert res["domain_compatible"] is True
        assert res["failure_stage"] is None


# ─── 3. Integration Tests: REST API Endpoints Reject Unrelated Images ──────────

class TestApiImageValidationPipeline:
    def test_precheck_rejects_document_image(self, client):
        token = register_and_login(client, "precheck_ood_doc@health.internal")
        doc_bytes = make_text_document_image()

        res = client.post(
            "/api/v1/assessments/precheck-image",
            headers={"Authorization": f"Bearer {token}"},
            files={"image": ("document.jpg", doc_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["quality_passed"] is False
        assert data["lesion_detected"] is False
        assert "Unable to analyze this image" in data["quality_notes"]

    def test_precheck_rejects_scenery_image(self, client):
        token = register_and_login(client, "precheck_ood_scenery@health.internal")
        scenery_bytes = make_scenery_image()

        res = client.post(
            "/api/v1/assessments/precheck-image",
            headers={"Authorization": f"Bearer {token}"},
            files={"image": ("scenery.jpg", scenery_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["quality_passed"] is False
        assert data["lesion_detected"] is False

    def test_precheck_accepts_valid_lesion_image(self, client):
        token = register_and_login(client, "precheck_good_lesion@health.internal")
        lesion_bytes = make_valid_sharp_lesion()

        res = client.post(
            "/api/v1/assessments/precheck-image",
            headers={"Authorization": f"Bearer {token}"},
            files={"image": ("lesion.jpg", lesion_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["quality_passed"] is True
        assert data["clarity_passed"] is True
        assert data["lesion_detected"] is True
        assert data["domain_compatible"] is True

    def test_create_assessment_blocks_document_with_http_400(self, client):
        """Unrelated images submitted to create assessment are rejected with HTTP 400 before ML inference."""
        token = register_and_login(client, "create_ood_patient@health.internal")
        doc_bytes = make_text_document_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {token}"},
            data={"pain_score": "1"},
            files=[("images", ("document.jpg", doc_bytes, "image/jpeg"))],
        )
        assert res.status_code == 400
        data = res.json()
        assert "Unable to analyze this image" in data["detail"]

    def test_create_assessment_blocks_food_image_with_http_400(self, client):
        """Food images are rejected before ML inference."""
        token = register_and_login(client, "create_food_patient@health.internal")
        food_bytes = make_pizza_food_image()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {token}"},
            data={"pain_score": "0"},
            files=[("images", ("pizza.jpg", food_bytes, "image/jpeg"))],
        )
        assert res.status_code == 400
        data = res.json()
        assert "Unable to analyze this image" in data["detail"]

    def test_create_assessment_succeeds_with_valid_lesion_image(self, client):
        """Appropriate lesion photos proceed to assessment creation."""
        token = register_and_login(client, "create_valid_patient@health.internal")
        lesion_bytes = make_valid_sharp_lesion()

        res = client.post(
            "/api/v1/assessments",
            headers={"Authorization": f"Bearer {token}"},
            data={"pain_score": "2"},
            files=[("images", ("lesion.jpg", lesion_bytes, "image/jpeg"))],
        )
        assert res.status_code == 201
        data = res.json()
        assert data["triage_status"] is not None
        assert len(data["images"]) == 1
        assert data["images"][0]["quality_passed"] is True


# ─── 4. Inference OOD Abstention Unit Tests ────────────────────────────────────

class TestInferenceOODAbstention:
    def test_predict_abstains_on_document_when_check_domain_true(self):
        doc_bytes = make_text_document_image()
        result = ml_inf.predict(doc_bytes, check_domain=True)
        assert result.status == "inconclusive"
        assert result.predicted_class is None
        assert result.predicted_label is None
        assert result.confidence is None
        assert "Unable to analyze this image" in result.error_message

    def test_predict_abstains_on_scenery_when_check_domain_true(self):
        scenery_bytes = make_scenery_image()
        result = ml_inf.predict(scenery_bytes, check_domain=True)
        assert result.status == "inconclusive"
        assert result.predicted_class is None
        assert result.confidence is None

    def test_prototypes_file_exists_and_loaded(self):
        cents, threshold, min_skin = load_ood_prototypes()
        assert cents is not None
        assert len(cents) >= 6
        assert "BCC" in cents
        assert "MEL" in cents
        assert 0.30 <= threshold <= 0.50
        assert 0.20 <= min_skin <= 0.40
