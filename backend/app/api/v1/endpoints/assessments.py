import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from app.schemas.assessment import (
    SymptomQuestionnaireInput,
    AssessmentResponse,
    TriStateAnswer,
)
from app.services.safety_engine import SafetyEngine

router = APIRouter()


@router.post(
    "/evaluate-safety",
    response_model=AssessmentResponse,
    summary="Evaluate Symptoms & Image Quality Through Safety Engine"
)
async def evaluate_safety(
    duration_weeks: Optional[int] = Form(None),
    duration_not_sure: bool = Form(False),
    itching: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    pain_score: int = Form(0),
    pain_not_sure: bool = Form(False),
    spontaneous_bleeding: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    rapid_growth_or_change: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    elevation_change: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    additional_notes: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None)
):
    """
    Submits structured symptoms and an optional uploaded smartphone image
    through the Deterministic Safety Engine and Image Quality Gate.
    
    Returns triage level, red-flag alerts, and cautious clinical guidance.
    Does NOT fabricate uncalibrated ML diagnostic labels.
    """
    symptoms = SymptomQuestionnaireInput(
        duration_weeks=duration_weeks,
        duration_not_sure=duration_not_sure,
        itching=itching,
        pain_score=pain_score,
        pain_not_sure=pain_not_sure,
        spontaneous_bleeding=spontaneous_bleeding,
        rapid_growth_or_change=rapid_growth_or_change,
        elevation_change=elevation_change,
        additional_notes=additional_notes
    )

    quality_passed = True
    quality_notes = "No image provided for optical quality evaluation."
    
    if image is not None:
        try:
            content = await image.read()
            passed, note, _ = SafetyEngine.check_image_quality(content)
            quality_passed = passed
            quality_notes = note
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Image upload validation failed: {str(e)}")

    safety_summary = SafetyEngine.synthesize_safety_summary(
        symptoms=symptoms,
        quality_passed=quality_passed,
        quality_notes=quality_notes
    )

    assessment_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    return AssessmentResponse(
        assessment_id=assessment_id,
        timestamp=timestamp,
        safety=safety_summary,
        model_prediction=None,  # Real ML model integration follows in Phase 4
        calibrated_confidence=None,
        is_uncertain=True,
        abstention_reason="Phase 1 Baseline: Model inference deferred to Phase 4 real pipeline."
    )
