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
    assert variance >= 80.0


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
