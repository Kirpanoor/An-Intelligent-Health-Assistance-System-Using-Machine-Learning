import io
from PIL import Image, ImageDraw, ImageFilter
from app.schemas.assessment import (
    SymptomQuestionnaireInput,
    TriStateAnswer,
    TriageLevel,
)
from app.services.safety_engine import SafetyEngine


def test_safety_engine_red_flag_bleeding():
    """
    Spontaneous bleeding must trigger red flags and urgent triage.
    """
    symptoms = SymptomQuestionnaireInput(
        spontaneous_bleeding=TriStateAnswer.YES,
        pain_score=2,
        rapid_growth_or_change=TriStateAnswer.NO
    )
    has_flags, reasons, triage = SafetyEngine.evaluate_symptoms(symptoms)
    assert has_flags is True
    assert any("bleeding" in r.lower() for r in reasons)
    assert triage == TriageLevel.URGENT_REFERRAL


def test_safety_engine_emergency_immediate():
    """
    Spontaneous bleeding combined with severe acute pain (>=8) triggers emergency immediate.
    """
    symptoms = SymptomQuestionnaireInput(
        spontaneous_bleeding=TriStateAnswer.YES,
        pain_score=9,
        rapid_growth_or_change=TriStateAnswer.YES
    )
    has_flags, reasons, triage = SafetyEngine.evaluate_symptoms(symptoms)
    assert has_flags is True
    assert triage == TriageLevel.EMERGENCY_IMMEDIATE


def test_safety_engine_not_sure_is_distinct():
    """
    CRITICAL RULE: NOT_SURE must never be treated as NO.
    An unsure answer on bleeding or rapid growth must be flagged for clinical review.
    """
    symptoms = SymptomQuestionnaireInput(
        spontaneous_bleeding=TriStateAnswer.NOT_SURE,
        rapid_growth_or_change=TriStateAnswer.NOT_SURE,
        pain_score=1
    )
    has_flags, reasons, _ = SafetyEngine.evaluate_symptoms(symptoms)
    assert has_flags is True
    assert any("uncertain" in r.lower() for r in reasons)


def test_image_quality_check_blurry(blurry_image_bytes):
    """
    A blurry or uniform test image must fail the Laplacian edge variance quality gate.
    """
    passed, note, variance = SafetyEngine.check_image_quality(blurry_image_bytes)
    assert passed is False
    assert "blurry" in note.lower() or "focus" in note.lower()


def test_image_quality_check_sharp(sharp_image_bytes):
    """
    A sharp, high-contrast test image must pass the quality gate.
    """
    passed, note, variance = SafetyEngine.check_image_quality(sharp_image_bytes)
    assert passed is True
    assert variance >= 35.0


def test_image_quality_check_moderate_focus_passes():
    """
    Regression test for the issue where images with ~42.33 sharpness failed.
    A focused skin spot with smooth skin surrounding it must pass the calibrated 35.0 threshold.
    """
    # Create smooth skin background with focused central spot
    img = Image.new("RGB", (300, 300), color=(235, 195, 175))
    draw = ImageDraw.Draw(img)
    # Draw a focused, structured lesion in the central region
    for r in range(40, 10, -5):
        draw.ellipse(
            [150 - r, 150 - r, 150 + r, 150 + r],
            fill=(120 + r * 2, 60 + r, 40),
            outline=(80, 35, 20),
            width=2
        )
    # Add texture/detail inside lesion
    for i in range(130, 170, 4):
        draw.line([(i, 135), (i, 165)], fill=(60, 25, 15), width=1)
        draw.line([(135, i), (165, i)], fill=(70, 30, 20), width=1)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    bytes_data = buf.getvalue()

    passed, note, score = SafetyEngine.check_image_quality(bytes_data)
    assert passed is True
    assert score >= 35.0
    assert "passed" in note.lower()


def test_image_quality_check_defocused_rejected():
    """
    Genuinely blurred images must be strictly rejected with clear retake advice.
    """
    # Create an image and apply significant blur
    img = Image.new("RGB", (300, 300), color=(235, 195, 175))
    draw = ImageDraw.Draw(img)
    draw.ellipse([110, 110, 190, 190], fill=(110, 50, 30), outline=(90, 40, 20), width=2)
    blurred = img.filter(ImageFilter.GaussianBlur(radius=3.0))

    buf = io.BytesIO()
    blurred.save(buf, format="JPEG", quality=85)
    bytes_data = buf.getvalue()

    passed, note, score = SafetyEngine.check_image_quality(bytes_data)
    assert passed is False
    assert score < 35.0
    assert "blurry" in note.lower() or "focus" in note.lower()
    assert "retaking" in note.lower() or "retake" in note.lower()


def test_image_quality_check_corner_artifact_anti_bypass():
    """
    SECURITY / INTEGRITY TEST:
    A blurred lesion image with sharp peripheral/corner artifacts (e.g. high-contrast
    ruler or table edge in the extreme corner) must NOT bypass the quality gate.
    The lesion region is out of focus (< 15.0), so corner artifacts must be ignored.
    """
    img = Image.new("RGB", (300, 300), color=(235, 195, 175))
    draw = ImageDraw.Draw(img)
    # Lesion in center
    draw.ellipse([120, 120, 180, 180], fill=(120, 60, 40))
    # Blur the entire clinical subject
    blurred = img.filter(ImageFilter.GaussianBlur(radius=2.5))

    # Add sharp, high-contrast corner markings in the outer 0..25px corner
    corner_draw = ImageDraw.Draw(blurred)
    for i in range(0, 25, 2):
        corner_draw.line([(i, 0), (i, 25)], fill=(0, 0, 0), width=2)
        corner_draw.line([(0, i), (25, i)], fill=(255, 255, 255), width=2)

    buf = io.BytesIO()
    blurred.save(buf, format="JPEG", quality=90)
    bytes_data = buf.getvalue()

    passed, note, score = SafetyEngine.check_image_quality(bytes_data)
    assert passed is False
    assert score < 35.0


def test_detailed_image_check_returns_guidance():
    """
    detailed_image_check must return structured optical metrics and informative user guidance.
    """
    # Blurry image
    img = Image.new("RGB", (200, 200), color=(200, 180, 160))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    res = SafetyEngine.detailed_image_check(buf.getvalue())
    assert res["quality_passed"] is False
    assert res["blur_score"] < 35.0
    assert "sharpness score" in res["quality_notes"].lower()


def test_evaluate_safety_endpoint_with_image(client, sharp_image_bytes):
    """
    Test the REST API endpoint /api/v1/assessments/evaluate-safety with symptoms and file.
    """
    files = {
        "image": ("test_lesion.jpg", sharp_image_bytes, "image/jpeg")
    }
    data = {
        "duration_weeks": 4,
        "itching": "YES",
        "pain_score": 1,
        "spontaneous_bleeding": "NO",
        "rapid_growth_or_change": "NO",
        "elevation_change": "NO",
        "additional_notes": "Mild periodic itching"
    }

    response = client.post("/api/v1/assessments/evaluate-safety", data=data, files=files)
    assert response.status_code == 200
    res_json = response.json()
    assert "assessment_id" in res_json
    assert res_json["safety"]["quality_passed"] is True
    assert res_json["safety"]["triage_level"] in [
        TriageLevel.ROUTINE_CONSULTATION.value,
        TriageLevel.MONITOR_AND_TRACK.value,
    ]
    assert "disclaimer" in res_json
