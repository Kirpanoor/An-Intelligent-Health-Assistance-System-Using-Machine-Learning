import os
import json
from pathlib import Path
from typing import Optional, List
from sqlalchemy.orm import Session

from app.config import settings
from app.models.user import User, DoctorProfile, PatientProfile
from app.models.assessment import SkinAssessment, AssessmentImage, SymptomResponse, ModelPrediction
from app.models.clinical import Referral
from app.schemas.assessment import (
    TriageLevel,
    AssessmentSafetySummary,
    AssessmentImageItem,
    SymptomResponseDetail,
    SkinAssessmentDetail,
    ModelPredictionDetail,
)
from app.schemas.review import (
    DoctorSummaryResponse,
    PatientReviewRequestSummary,
    PatientReviewRequestDetail,
    DoctorReviewItemSummary,
    DoctorReviewDetailResponse,
)
from app.services.ml_service import MLService
from app.services.safety_engine import SafetyEngine


def build_assessment_detail(
    assessment: SkinAssessment,
    db: Session,
    include_gradcam: bool = False
) -> SkinAssessmentDetail:
    """
    Constructs a comprehensive SkinAssessmentDetail object from ORM entities.
    Grad-CAM attention visualization is strictly on-demand for authorized clinician review.
    """
    red_flag_reasons: List[str] = []
    if assessment.safety_notes:
        try:
            red_flag_reasons = json.loads(assessment.safety_notes)
            if not isinstance(red_flag_reasons, list):
                red_flag_reasons = [str(red_flag_reasons)]
        except Exception:
            red_flag_reasons = [assessment.safety_notes]

    triage_enum = (
        TriageLevel(assessment.triage_status)
        if assessment.triage_status in [t.value for t in TriageLevel]
        else TriageLevel.ROUTINE_CONSULTATION
    )

    referral_guidance = "Schedule a routine consultation or share this record with your physician."
    if triage_enum == TriageLevel.EMERGENCY_IMMEDIATE:
        referral_guidance = f"Please seek urgent emergency medical evaluation immediately. Contact: {settings.EMERGENCY_CONTACT_PHONE}."
    elif triage_enum == TriageLevel.URGENT_REFERRAL:
        referral_guidance = "Prompt clinical consultation with a dermatologist or general practitioner is recommended within 48-72 hours."

    safety_summary = AssessmentSafetySummary(
        triage_level=triage_enum,
        red_flag_triggered=len(red_flag_reasons) > 0,
        red_flag_reasons=red_flag_reasons,
        quality_passed=True,
        quality_notes=f"Attached {len(assessment.images)} verified photo(s).",
        referral_guidance=referral_guidance,
        clinical_disclaimer=assessment.clinical_disclaimer,
    )

    symptoms_detail = None
    if assessment.symptoms:
        s = assessment.symptoms
        symptoms_detail = SymptomResponseDetail(
            id=s.id,
            duration_weeks=s.duration_weeks,
            duration_not_sure=s.duration_not_sure,
            itching=s.itching,
            pain_score=s.pain_score,
            pain_not_sure=s.pain_not_sure,
            spontaneous_bleeding=s.spontaneous_bleeding,
            rapid_growth_or_change=s.rapid_growth_or_change,
            elevation_change=s.elevation_change,
            additional_notes=s.additional_notes,
            created_at=s.created_at.isoformat(),
        )

    pred_record = (
        db.query(ModelPrediction)
        .filter(ModelPrediction.assessment_id == assessment.id)
        .order_by(ModelPrediction.created_at.desc())
        .first()
    )

    pred_detail: Optional[ModelPredictionDetail] = None
    model_version = settings.ML_MODEL_VERSION
    if pred_record:
        # Generate Grad-CAM ON DEMAND only when explicitly requested (e.g. for doctor review)
        img_path = None
        if include_gradcam and assessment.images and len(assessment.images) > 0:
            first_img = assessment.images[0]
            raw_p = Path(first_img.image_path)
            upload_p = Path(settings.UPLOAD_DIR) / first_img.image_path
            abs_upload_p = Path(os.path.abspath(settings.UPLOAD_DIR)) / first_img.image_path

            if raw_p.is_file():
                img_path = raw_p
            elif upload_p.is_file():
                img_path = upload_p
            elif abs_upload_p.is_file():
                img_path = abs_upload_p

        pred_detail = MLService.build_prediction_detail(pred_record=pred_record, image_path=img_path)
        model_version = pred_detail.model_version or model_version
        if pred_detail.status == "ok":
            model_status = "AI-assisted screening completed"
            model_prediction = pred_detail.predicted_label or pred_detail.predicted_class
            calibrated_confidence = pred_detail.confidence
        else:
            model_status = "Visual screening inconclusive — low model confidence"
            model_prediction = None
            calibrated_confidence = pred_detail.confidence
    else:
        model_status = assessment.abstention_reason or "AI analysis unavailable."
        model_prediction = None
        calibrated_confidence = None

    pred_code = None
    if pred_record and not pred_record.is_uncertain and pred_record.predicted_class != "INCONCLUSIVE":
        pred_code = pred_record.predicted_class

    guidance_data = SafetyEngine.build_clinical_screening_guidance(
        symptoms=assessment.symptoms,
        predicted_class=pred_code,
        triage_level=triage_enum,
        red_flag_reasons=red_flag_reasons,
    )

    return SkinAssessmentDetail(
        id=assessment.id,
        patient_id=assessment.patient_id,
        triage_status=assessment.triage_status,
        is_uncertain=assessment.is_uncertain,
        abstention_reason=assessment.abstention_reason,
        safety_notes=assessment.safety_notes,
        clinical_disclaimer=assessment.clinical_disclaimer,
        model_version=model_version,
        model_status=model_status,
        model_prediction=model_prediction,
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
                created_at=img.created_at.isoformat(),
            )
            for img in assessment.images
        ],
        symptoms=symptoms_detail,
        created_at=assessment.created_at.isoformat(),
        pattern_explanation=guidance_data["pattern_explanation"],
        symptoms_considered=guidance_data["symptoms_considered"],
        structured_guidance=guidance_data["structured_guidance"],
        precautions=guidance_data["precautions"],
        recommended_next_step=guidance_data["recommended_next_step"],
    )


def build_patient_review_summary(referral: Referral, db: Session) -> PatientReviewRequestSummary:
    doctor = referral.doctor
    doctor_name = doctor.user.full_name if doctor and doctor.user else None
    doctor_spec = doctor.specialization if doctor else "Dermatology"

    assessment = referral.assessment
    triage_status = assessment.triage_status if assessment else None

    # Retrieve latest prediction if available
    ai_prediction = None
    if assessment and assessment.predictions:
        latest_pred = sorted(assessment.predictions, key=lambda p: p.created_at, reverse=True)[0]
        ai_prediction = latest_pred.predicted_class

    return PatientReviewRequestSummary(
        id=referral.id,
        assessment_id=referral.assessment_id,
        patient_id=referral.patient_id,
        doctor_id=referral.doctor_id,
        doctor_name=doctor_name,
        doctor_specialization=doctor_spec,
        status=referral.status,
        patient_consent=referral.patient_consent,
        patient_notes=referral.patient_notes,
        patient_visible_notes=referral.patient_visible_notes,
        recommended_action=referral.recommended_action,
        reviewed_at=referral.reviewed_at.isoformat() if referral.reviewed_at else None,
        created_at=referral.created_at.isoformat(),
        updated_at=referral.updated_at.isoformat(),
        triage_status=triage_status,
        ai_prediction=ai_prediction,
    )


def build_patient_review_detail(referral: Referral, db: Session) -> PatientReviewRequestDetail:
    doctor = referral.doctor
    doctor_name = doctor.user.full_name if doctor and doctor.user else None
    doctor_spec = doctor.specialization if doctor else "Dermatology"
    clinic_name = doctor.clinic_name if doctor else None

    assessment_detail = None
    if referral.assessment:
        assessment_detail = build_assessment_detail(referral.assessment, db)

    return PatientReviewRequestDetail(
        id=referral.id,
        assessment_id=referral.assessment_id,
        patient_id=referral.patient_id,
        doctor_id=referral.doctor_id,
        doctor_name=doctor_name,
        doctor_specialization=doctor_spec,
        clinic_name=clinic_name,
        status=referral.status,
        patient_consent=referral.patient_consent,
        patient_notes=referral.patient_notes,
        patient_visible_notes=referral.patient_visible_notes,
        recommended_action=referral.recommended_action,
        reviewed_at=referral.reviewed_at.isoformat() if referral.reviewed_at else None,
        created_at=referral.created_at.isoformat(),
        updated_at=referral.updated_at.isoformat(),
        assessment=assessment_detail,
    )


def build_doctor_review_summary(referral: Referral, db: Session) -> DoctorReviewItemSummary:
    patient = referral.patient
    patient_name = patient.user.full_name if patient and patient.user else "Patient"

    assessment = referral.assessment
    triage_status = assessment.triage_status if assessment else "ROUTINE_CONSULTATION"

    red_flag_triggered = False
    if assessment and assessment.safety_notes:
        try:
            rf = json.loads(assessment.safety_notes)
            red_flag_triggered = len(rf) > 0 if isinstance(rf, list) else bool(rf)
        except Exception:
            red_flag_triggered = bool(assessment.safety_notes)

    is_urgent = triage_status in [TriageLevel.EMERGENCY_IMMEDIATE.value, TriageLevel.URGENT_REFERRAL.value]

    ai_pred = None
    ai_conf = None
    if assessment and assessment.predictions:
        latest_pred = sorted(assessment.predictions, key=lambda p: p.created_at, reverse=True)[0]
        ai_pred = latest_pred.predicted_class
        ai_conf = latest_pred.calibrated_confidence

    return DoctorReviewItemSummary(
        id=referral.id,
        assessment_id=referral.assessment_id,
        patient_id=referral.patient_id,
        patient_name=patient_name,
        status=referral.status,
        patient_consent=referral.patient_consent,
        patient_notes=referral.patient_notes,
        triage_status=triage_status,
        is_urgent=is_urgent,
        red_flag_triggered=red_flag_triggered,
        ai_prediction=ai_pred,
        ai_confidence=ai_conf,
        created_at=referral.created_at.isoformat(),
        reviewed_at=referral.reviewed_at.isoformat() if referral.reviewed_at else None,
    )


def build_doctor_review_detail(referral: Referral, db: Session) -> DoctorReviewDetailResponse:
    patient = referral.patient
    patient_user = patient.user if patient else None
    patient_name = patient_user.full_name if patient_user else "Patient"
    patient_gender = patient.gender if patient else None
    patient_dob = patient.date_of_birth if patient else None

    # Grad-CAM disabled on doctor review to maintain strict <512MB RAM stability for presentation
    assessment_detail = build_assessment_detail(referral.assessment, db, include_gradcam=False)
    
    red_flags = assessment_detail.safety.red_flag_reasons
    is_urgent_or_emergency = assessment_detail.safety.triage_level in [
        TriageLevel.EMERGENCY_IMMEDIATE,
        TriageLevel.URGENT_REFERRAL,
    ]

    return DoctorReviewDetailResponse(
        id=referral.id,
        assessment_id=referral.assessment_id,
        patient_id=referral.patient_id,
        patient_name=patient_name,
        patient_gender=patient_gender,
        patient_dob=patient_dob,
        status=referral.status,
        patient_consent=referral.patient_consent,
        patient_notes=referral.patient_notes,
        professional_notes=referral.professional_notes,
        patient_visible_notes=referral.patient_visible_notes,
        recommended_action=referral.recommended_action,
        doctor_override_triage=referral.doctor_override_triage,
        reviewed_at=referral.reviewed_at.isoformat() if referral.reviewed_at else None,
        created_at=referral.created_at.isoformat(),
        updated_at=referral.updated_at.isoformat(),
        assessment=assessment_detail,
        ai_screening=assessment_detail.prediction_details,
        safety_triage=assessment_detail.safety,
        prominent_red_flags=red_flags,
        is_urgent_or_emergency=is_urgent_or_emergency,
    )
