"""
Skin Health Assessment endpoints:
  - POST /api/v1/assessments                — Create a new patient skin assessment (1-3 images + symptoms)
  - GET  /api/v1/assessments                — Retrieve patient's assessment history
  - GET  /api/v1/assessments/{id}           — Retrieve full details of a specific assessment
  - GET  /api/v1/assessments/{id}/images/{img_id} — Securely serve an uploaded assessment image
  - POST /api/v1/assessments/precheck-image — Real-time optical quality pre-check for an uploaded image
  - POST /api/v1/assessments/evaluate-safety — Stateless safety evaluation (Phase 1 backward compatibility)
"""

import os
import io
import gc
import json
import uuid
import hashlib
import datetime
from datetime import timezone
from typing import List, Optional
import logging
from PIL import Image

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Request, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.core.database import get_db
from app.core.deps import require_patient, get_current_active_user
from app.models.user import User, UserRole, PatientProfile
from app.models.assessment import SkinAssessment, AssessmentImage, SymptomResponse, ModelVersion, ModelPrediction
from app.models.clinical import Referral
from app.models.audit import AuditLog
from app.services.review_service import build_assessment_detail

from app.schemas.assessment import (
    TriStateAnswer,
    TriageLevel,
    SymptomQuestionnaireInput,
    AssessmentSafetySummary,
    AssessmentResponse,
    AssessmentImageItem,
    SymptomResponseDetail,
    SkinAssessmentSummary,
    SkinAssessmentDetail,
    ImageQualityCheckResponse,
    ModelPredictionDetail,
)
from app.services.safety_engine import SafetyEngine
from app.services.ml_service import MLService, CLASS_LABELS

router = APIRouter()


def _log_audit(
    db: Session,
    action_type: str,
    user_id: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    details: Optional[dict] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    """Write an immutable audit log entry."""
    try:
        entry = AuditLog(
            user_id=user_id,
            action_type=action_type,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            details_json=json.dumps(details) if details else None,
        )
        db.add(entry)
        db.commit()
    except Exception:
        db.rollback()


# ─── 1. Real-time Optical Precheck ─────────────────────────────────────────────

@router.post(
    "/precheck-image",
    response_model=ImageQualityCheckResponse,
    summary="Real-time optical quality pre-check for a single image"
)
async def precheck_image(
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
):
    """
    Validates image resolution, format, illumination, and blur variance.
    Provides immediate feedback so the patient can retake poor-quality photos
    before final assessment submission.
    """
    try:
        content = await image.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read image file: {str(e)}"
        )

    if not content or len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty."
        )

    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB."
        )

    # Downsample extremely large camera captures (>1280px) to prevent memory spikes in 512MB RAM
    try:
        with Image.open(io.BytesIO(content)) as pil_img:
            if pil_img.width > 1280 or pil_img.height > 1280:
                pil_img.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                out_buf = io.BytesIO()
                save_fmt = "PNG" if pil_img.format == "PNG" else "JPEG"
                pil_img.save(out_buf, format=save_fmt, quality=90)
                content = out_buf.getvalue()
    except Exception:
        pass

    try:
        check_res = SafetyEngine.detailed_image_check(content)
    except Exception as exc:
        logger.error(f"Image precheck failed unexpectedly: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image quality pre-check failed: {str(exc)}"
        )
    finally:
        gc.collect()

    return ImageQualityCheckResponse(
        quality_passed=check_res["quality_passed"],
        quality_notes=check_res["quality_notes"],
        blur_score=check_res["blur_score"],
        illumination_mean=check_res["illumination_mean"],
        width=check_res["width"],
        height=check_res["height"],
        clarity_passed=check_res.get("clarity_passed", True),
        lesion_detected=check_res.get("lesion_detected", True),
        domain_compatible=check_res.get("domain_compatible", True),
        failure_stage=check_res.get("failure_stage"),
        skin_fraction=check_res.get("skin_fraction"),
        domain_similarity=check_res.get("domain_similarity"),
    )


# ─── 2. Create Assessment ──────────────────────────────────────────────────────

@router.post(
    "",
    response_model=SkinAssessmentDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new Skin Health Assessment for authenticated patient"
)
@router.post(
    "/",
    response_model=SkinAssessmentDetail,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False
)
async def create_assessment(
    request: Request,
    duration_weeks: Optional[int] = Form(None),
    duration_not_sure: bool = Form(False),
    itching: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    pain_score: int = Form(0),
    pain_not_sure: bool = Form(False),
    spontaneous_bleeding: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    rapid_growth_or_change: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    elevation_change: TriStateAnswer = Form(TriStateAnswer.NOT_SURE),
    additional_notes: Optional[str] = Form(None),
    images: List[UploadFile] = File(...),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    """
    Submits 1 to 3 skin images and structured symptoms for a patient.
    
    Workflow:
    1. Enforces authenticated PATIENT role.
    2. Validates image count (1-3), file size, and optical quality (blur & lighting).
    3. Rejects corrupted or poor-quality photos with actionable guidance.
    4. Evaluates symptoms through the deterministic Safety Engine.
    5. Saves images securely to local storage with cryptographic hashes.
    6. Persists SkinAssessment, AssessmentImage, and SymptomResponse records.
    7. Returns full triage outcome, next steps, and research prototype disclaimers.
    """
    # 1. Verify Patient Profile
    patient_profile = current_user.patient_profile
    if not patient_profile:
        patient_profile = PatientProfile(user_id=current_user.id)
        db.add(patient_profile)
        db.commit()
        db.refresh(patient_profile)

    # 2. Validate Image Count
    if not images or len(images) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one skin image is required for assessment."
        )

    if len(images) > 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A maximum of 3 skin images can be uploaded per assessment."
        )

    # 3. Read & Validate Each Image
    validated_image_data = []
    upload_dir = os.path.abspath(settings.UPLOAD_DIR)
    os.makedirs(upload_dir, exist_ok=True)

    for idx, img_file in enumerate(images):
        try:
            raw_bytes = await img_file.read()
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Image {idx + 1} could not be read: {str(e)}"
            )

        if not raw_bytes or len(raw_bytes) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Image {idx + 1} is empty."
            )

        if len(raw_bytes) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Image {idx + 1} exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB}MB."
            )

        ext = "jpg"
        if img_file.filename and "." in img_file.filename:
            raw_ext = img_file.filename.rsplit(".", 1)[1].lower()
            if raw_ext in ["jpeg", "jpg", "png"]:
                ext = raw_ext

        # Downsample extremely large camera captures (>1280px) to prevent memory spikes in 512MB RAM
        try:
            with Image.open(io.BytesIO(raw_bytes)) as pil_img:
                if pil_img.width > 1280 or pil_img.height > 1280:
                    pil_img.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                    out_buf = io.BytesIO()
                    save_fmt = "PNG" if ext == "png" else "JPEG"
                    pil_img.save(out_buf, format=save_fmt, quality=90)
                    raw_bytes = out_buf.getvalue()
        except Exception:
            pass

        # Run physical optical quality check
        try:
            check_res = SafetyEngine.detailed_image_check(raw_bytes)
        except Exception as exc:
            logger.error(f"Image {idx + 1} validation failed unexpectedly: {exc}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Image {idx + 1} could not be validated: {str(exc)}"
            )

        if not check_res["quality_passed"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Image {idx + 1} quality check failed: {check_res['quality_notes']} Please retake or replace this photo."
            )

        file_hash = hashlib.md5(raw_bytes).hexdigest()

        validated_image_data.append({
            "bytes": raw_bytes,
            "hash": file_hash,
            "ext": ext,
            "blur_score": check_res["blur_score"],
            "illumination_mean": check_res["illumination_mean"],
            "quality_passed": True,
            "quality_notes": check_res["quality_notes"]
        })

    # 4. Run real ML inference on primary validated image (Standard fast inference)
    primary_image_bytes = validated_image_data[0]["bytes"]
    inf_result = MLService.run_inference(primary_image_bytes, include_gradcam=False)
    gc.collect()

    # 5. Construct and evaluate symptoms with deterministic safety engine
    symptoms_input = SymptomQuestionnaireInput(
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

    safety_summary = SafetyEngine.synthesize_safety_summary(
        symptoms=symptoms_input,
        quality_passed=True,
        quality_notes=f"Validated {len(validated_image_data)} image(s) through optical quality gate.",
        ml_class=inf_result.predicted_class if inf_result.status == "ok" else None,
        calibrated_confidence=inf_result.confidence if inf_result.status == "ok" else None
    )

    # Determine uncertainty, model status, and abstention reason
    if inf_result.status == "ok":
        is_uncertain = safety_summary.red_flag_triggered
        abstention_reason = None
        model_status = "AI-assisted screening completed"
        model_prediction_label = inf_result.predicted_label or inf_result.predicted_class
        calibrated_confidence = inf_result.confidence
    elif inf_result.status == "inconclusive":
        is_uncertain = True
        abstention_reason = "Model confidence below reliability threshold (0.60). Inconclusive visual screening."
        model_status = "Visual screening inconclusive — low model confidence"
        model_prediction_label = None
        calibrated_confidence = inf_result.confidence
    elif inf_result.status == "model_unavailable":
        is_uncertain = True
        abstention_reason = inf_result.error_message or "Trained model checkpoint not found."
        model_status = "AI model unavailable"
        model_prediction_label = None
        calibrated_confidence = None
    else:  # "error"
        is_uncertain = True
        abstention_reason = inf_result.error_message or "Model inference error occurred."
        model_status = "AI inference failed"
        model_prediction_label = None
        calibrated_confidence = None

    # 6. Create SkinAssessment record
    assessment_id = str(uuid.uuid4())
    now = datetime.datetime.now(timezone.utc)

    assessment = SkinAssessment(
        id=assessment_id,
        patient_id=patient_profile.id,
        triage_status=safety_summary.triage_level.value,
        is_uncertain=is_uncertain,
        abstention_reason=abstention_reason,
        safety_notes=json.dumps(safety_summary.red_flag_reasons),
        clinical_disclaimer=safety_summary.clinical_disclaimer,
        created_at=now
    )
    db.add(assessment)
    db.flush()

    # 7. Save images to disk and DB
    db_images = []
    for idx, item in enumerate(validated_image_data):
        img_id = str(uuid.uuid4())
        filename = f"{assessment_id}_{idx}_{img_id[:8]}.{item['ext']}"
        filepath = os.path.join(upload_dir, filename)

        with open(filepath, "wb") as f:
            f.write(item["bytes"])

        assessment_img = AssessmentImage(
            id=img_id,
            assessment_id=assessment_id,
            image_path=filename,
            file_hash_md5=item["hash"],
            blur_score=item["blur_score"],
            illumination_mean=item["illumination_mean"],
            quality_passed=True,
            quality_notes=item["quality_notes"],
            created_at=now
        )
        db.add(assessment_img)
        db_images.append(assessment_img)

    # 8. Save structured symptom responses
    symptom_id = str(uuid.uuid4())
    db_symptoms = SymptomResponse(
        id=symptom_id,
        assessment_id=assessment_id,
        duration_weeks=duration_weeks,
        duration_not_sure=duration_not_sure,
        itching=itching.value if hasattr(itching, "value") else str(itching),
        pain_score=pain_score,
        pain_not_sure=pain_not_sure,
        spontaneous_bleeding=spontaneous_bleeding.value if hasattr(spontaneous_bleeding, "value") else str(spontaneous_bleeding),
        rapid_growth_or_change=rapid_growth_or_change.value if hasattr(rapid_growth_or_change, "value") else str(rapid_growth_or_change),
        elevation_change=elevation_change.value if hasattr(elevation_change, "value") else str(elevation_change),
        additional_notes=additional_notes,
        created_at=now
    )
    db.add(db_symptoms)

    # 9. Save ML Prediction record (if inference was executed)
    pred_record = MLService.persist_prediction(
        db=db,
        assessment_id=assessment_id,
        inference_result=inf_result
    )

    db.commit()
    db.refresh(assessment)

    # 10. Audit log
    ip = request.client.host if request.client else None
    _log_audit(
        db,
        action_type="ASSESSMENT_CREATED",
        user_id=current_user.id,
        resource_type="SkinAssessment",
        resource_id=assessment.id,
        details={
            "triage_status": assessment.triage_status,
            "images_count": len(validated_image_data),
            "red_flags": safety_summary.red_flag_reasons,
            "ml_status": inf_result.status,
            "predicted_class": inf_result.predicted_class,
        },
        ip_address=ip,
        user_agent=request.headers.get("user-agent")
    )

    pred_detail = MLService.build_prediction_detail(
        pred_record=pred_record,
        inference_result=inf_result
    )

    screening_guidance = SafetyEngine.build_clinical_screening_guidance(
        symptoms=symptoms_input,
        predicted_class=inf_result.predicted_class if inf_result.status == "ok" else None,
        triage_level=safety_summary.triage_level,
        red_flag_reasons=safety_summary.red_flag_reasons,
    )

    return SkinAssessmentDetail(
        id=assessment.id,
        patient_id=assessment.patient_id,
        triage_status=assessment.triage_status,
        is_uncertain=assessment.is_uncertain,
        abstention_reason=assessment.abstention_reason,
        safety_notes=assessment.safety_notes,
        clinical_disclaimer=assessment.clinical_disclaimer,
        model_version=inf_result.model_version or settings.ML_MODEL_VERSION,
        model_status=model_status,
        model_prediction=model_prediction_label,
        calibrated_confidence=calibrated_confidence,
        prediction_details=pred_detail,
        safety=safety_summary,
        images=[
            AssessmentImageItem(
                id=img.id,
                file_hash_md5=img.file_hash_md5,
                blur_score=img.blur_score,
                illumination_mean=img.illumination_mean,
                quality_passed=img.quality_passed,
                quality_notes=img.quality_notes,
                created_at=img.created_at.isoformat()
            )
            for img in db_images
        ],
        symptoms=SymptomResponseDetail(
            id=db_symptoms.id,
            duration_weeks=db_symptoms.duration_weeks,
            duration_not_sure=db_symptoms.duration_not_sure,
            itching=db_symptoms.itching,
            pain_score=db_symptoms.pain_score,
            pain_not_sure=db_symptoms.pain_not_sure,
            spontaneous_bleeding=db_symptoms.spontaneous_bleeding,
            rapid_growth_or_change=db_symptoms.rapid_growth_or_change,
            elevation_change=db_symptoms.elevation_change,
            additional_notes=db_symptoms.additional_notes,
            created_at=db_symptoms.created_at.isoformat()
        ),
        created_at=assessment.created_at.isoformat(),
        pattern_explanation=screening_guidance["pattern_explanation"],
        symptoms_considered=screening_guidance["symptoms_considered"],
        structured_guidance=screening_guidance["structured_guidance"],
        precautions=screening_guidance["precautions"],
        recommended_next_step=screening_guidance["recommended_next_step"],
    )


# ─── 3. List Patient Assessment History ─────────────────────────────────────────

@router.get(
    "",
    response_model=List[SkinAssessmentSummary],
    summary="Retrieve assessment history for the authenticated patient"
)
@router.get(
    "/",
    response_model=List[SkinAssessmentSummary],
    include_in_schema=False
)
def get_assessment_history(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    """
    Returns the list of skin assessments created by the authenticated patient.
    Strictly isolated: patients cannot view assessments belonging to others.
    """
    patient_profile = current_user.patient_profile
    if not patient_profile:
        return []

    assessments = (
        db.query(SkinAssessment)
        .filter(SkinAssessment.patient_id == patient_profile.id)
        .order_by(SkinAssessment.created_at.desc())
        .all()
    )

    results = []
    for a in assessments:
        symptom_notes = []
        if a.symptoms:
            if a.symptoms.itching == "YES":
                symptom_notes.append("Itching")
            if a.symptoms.pain_score > 0:
                symptom_notes.append(f"Pain {a.symptoms.pain_score}/10")
            if a.symptoms.spontaneous_bleeding == "YES":
                symptom_notes.append("Bleeding")
            if a.symptoms.rapid_growth_or_change == "YES":
                symptom_notes.append("Rapid change")

        summary_text = ", ".join(symptom_notes) if symptom_notes else "Routine screening"
        red_flag_triggered = a.triage_status in [
            TriageLevel.EMERGENCY_IMMEDIATE.value,
            TriageLevel.URGENT_REFERRAL.value
        ]

        pred_record = a.predictions[0] if a.predictions else None
        pred_label = None
        pred_conf = None
        if pred_record:
            if not pred_record.is_uncertain and pred_record.predicted_class != "INCONCLUSIVE":
                pred_label = CLASS_LABELS.get(pred_record.predicted_class, pred_record.predicted_class)
                pred_conf = pred_record.calibrated_confidence
            else:
                pred_label = "Inconclusive screening"
                pred_conf = pred_record.calibrated_confidence

        results.append(SkinAssessmentSummary(
            id=a.id,
            patient_id=a.patient_id,
            triage_status=a.triage_status,
            is_uncertain=a.is_uncertain,
            image_count=len(a.images),
            red_flag_triggered=red_flag_triggered,
            summary=summary_text,
            created_at=a.created_at.isoformat(),
            model_prediction=pred_label,
            calibrated_confidence=pred_conf,
            prediction_label=pred_label
        ))

    return results


# ─── 4. Get Assessment Details ─────────────────────────────────────────────────

@router.get(
    "/{assessment_id}",
    response_model=SkinAssessmentDetail,
    summary="Retrieve details for a specific skin assessment"
)
def get_assessment_detail(
    assessment_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Returns full record for an assessment with strict patient-level access control.
    """
    assessment = db.query(SkinAssessment).filter(SkinAssessment.id == assessment_id).first()
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment record not found."
        )

    # Strict Access Control: Patients can only access their own assessments
    if current_user.role == UserRole.PATIENT.value:
        if not current_user.patient_profile or assessment.patient_id != current_user.patient_profile.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own assessment records."
            )
    elif current_user.role == UserRole.DOCTOR.value:
        if not current_user.doctor_profile:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Doctor profile required."
            )
        referral = (
            db.query(Referral)
            .filter(
                Referral.assessment_id == assessment_id,
                Referral.doctor_id == current_user.doctor_profile.id,
            )
            .first()
        )
        if not referral:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. This assessment has not been shared with you."
            )

    return build_assessment_detail(assessment, db)



# ─── 5. Secure Image Serving ───────────────────────────────────────────────────

@router.get(
    "/{assessment_id}/images/{image_id}",
    summary="Securely view or download an assessment image"
)
def get_assessment_image_file(
    assessment_id: str,
    image_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Serves the raw image file after verifying ownership and access permissions.
    """
    assessment = db.query(SkinAssessment).filter(SkinAssessment.id == assessment_id).first()
    if not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")

    if current_user.role == UserRole.PATIENT.value:
        if not current_user.patient_profile or assessment.patient_id != current_user.patient_profile.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You cannot access images from other patient records."
            )
    elif current_user.role == UserRole.DOCTOR.value:
        if not current_user.doctor_profile:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Doctor profile required."
            )
        referral = (
            db.query(Referral)
            .filter(
                Referral.assessment_id == assessment_id,
                Referral.doctor_id == current_user.doctor_profile.id,
            )
            .first()
        )
        if not referral:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You do not have permission to view images for this unshared assessment."
            )


    image_record = (
        db.query(AssessmentImage)
        .filter(AssessmentImage.id == image_id, AssessmentImage.assessment_id == assessment_id)
        .first()
    )
    if not image_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image record not found.")

    upload_dir = os.path.abspath(settings.UPLOAD_DIR)
    file_path = os.path.join(upload_dir, image_record.image_path)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file missing from storage.")

    media_type = "image/jpeg"
    if image_record.image_path.lower().endswith(".png"):
        media_type = "image/png"

    return FileResponse(file_path, media_type=media_type)


# ─── 6. Stateless Safety Evaluation (Phase 1 Compatibility) ────────────────────

@router.post(
    "/evaluate-safety",
    response_model=AssessmentResponse,
    summary="Evaluate Symptoms & Image Quality Through Safety Engine (Stateless)"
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

    model_pred_label = None
    model_confidence = None
    model_version = settings.ML_MODEL_VERSION
    model_status = "No image provided for optical analysis."
    abstention_reason = "No image provided for optical analysis."
    is_uncertain = True
    pred_detail = None
    inf_res = None

    if image is not None:
        try:
            content = await image.read()
            # Downsample if excessive (>1280px)
            try:
                with Image.open(io.BytesIO(content)) as pil_img:
                    if pil_img.width > 1280 or pil_img.height > 1280:
                        pil_img.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                        out_buf = io.BytesIO()
                        pil_img.save(out_buf, format="JPEG", quality=90)
                        content = out_buf.getvalue()
            except Exception:
                pass

            passed, note, _ = SafetyEngine.check_image_quality(content)
            quality_passed = passed
            quality_notes = note
            if quality_passed:
                inf_res = MLService.run_inference(content)
                gc.collect()
                pred_detail = MLService.build_prediction_detail(pred_record=None, inference_result=inf_res)
                model_version = inf_res.model_version or model_version
                if inf_res.status == "ok":
                    model_status = "AI-assisted screening completed"
                    model_pred_label = inf_res.predicted_label or inf_res.predicted_class
                    model_confidence = inf_res.confidence
                    abstention_reason = None
                    is_uncertain = False
                elif inf_res.status == "inconclusive":
                    model_status = "Visual screening inconclusive — low model confidence"
                    abstention_reason = "Model confidence below reliability threshold (0.60)."
                    is_uncertain = True
                elif inf_res.status == "model_unavailable":
                    model_status = "AI model unavailable"
                    abstention_reason = inf_res.error_message or "Trained model checkpoint not found."
                    is_uncertain = True
                else:
                    model_status = "AI inference failed"
                    abstention_reason = inf_res.error_message or "Model inference error occurred."
                    is_uncertain = True
            else:
                model_status = "Image quality check failed."
                abstention_reason = "Image failed optical quality verification."
                is_uncertain = True
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Image upload validation failed: {str(e)}")

    safety_summary = SafetyEngine.synthesize_safety_summary(
        symptoms=symptoms,
        quality_passed=quality_passed,
        quality_notes=quality_notes,
        ml_class=inf_res.predicted_class if inf_res and inf_res.status == "ok" else None,
        calibrated_confidence=inf_res.confidence if inf_res and inf_res.status == "ok" else None
    )

    assessment_id = str(uuid.uuid4())
    timestamp = datetime.datetime.now(timezone.utc).isoformat()

    return AssessmentResponse(
        assessment_id=assessment_id,
        timestamp=timestamp,
        safety=safety_summary,
        model_prediction=model_pred_label,
        calibrated_confidence=model_confidence,
        model_version=model_version,
        model_status=model_status,
        class_probabilities=inf_res.class_probabilities if inf_res else None,
        prediction_details=pred_detail,
        is_uncertain=is_uncertain,
        abstention_reason=abstention_reason
    )
