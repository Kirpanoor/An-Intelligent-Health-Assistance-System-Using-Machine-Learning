from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.schemas.assessment import (
    SkinAssessmentDetail,
    AssessmentSafetySummary,
    ModelPredictionDetail,
)


class ReviewStatus(str, Enum):
    """
    Standard lifecycle statuses for a clinical referral / review request.
    """
    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    REVIEWED = "REVIEWED"
    FOLLOW_UP_REQUIRED = "FOLLOW_UP_REQUIRED"
    INFORMATION_REQUESTED = "INFORMATION_REQUESTED"
    CANCELLED = "CANCELLED"


class ShareAssessmentRequest(BaseModel):
    """
    Schema for a patient initiating an assessment share with a clinician.
    Explicit consent is strictly mandatory and cannot be omitted.
    """
    assessment_id: str = Field(..., description="ID of the patient-owned SkinAssessment to share")
    doctor_id: str = Field(..., description="Target DoctorProfile ID or User ID of the clinician")
    patient_consent: bool = Field(..., description="Explicit confirmation of patient consent to share clinical data")
    patient_notes: Optional[str] = Field(None, max_length=1000, description="Optional note or context from the patient")



class DoctorSummaryResponse(BaseModel):
    """
    Public clinician directory summary for patient doctor selection.
    """
    id: str
    user_id: str
    full_name: str
    specialization: str
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None
    is_verified: bool = False

    class Config:
        from_attributes = True


class PatientReviewRequestSummary(BaseModel):
    """
    Summary view of a referral request shown in the patient dashboard.
    """
    id: str
    assessment_id: str
    patient_id: str
    doctor_id: str
    doctor_name: Optional[str] = None
    doctor_specialization: Optional[str] = None
    status: str
    patient_consent: bool
    patient_notes: Optional[str] = None
    patient_visible_notes: Optional[str] = None
    recommended_action: Optional[str] = None
    reviewed_at: Optional[str] = None
    created_at: str
    updated_at: str
    triage_status: Optional[str] = None
    ai_prediction: Optional[str] = None


class PatientReviewRequestDetail(BaseModel):
    """
    Full view of a review request for the authenticated patient.
    Note: Internal/private doctor notes are strictly excluded from this schema.
    """
    id: str
    assessment_id: str
    patient_id: str
    doctor_id: str
    doctor_name: Optional[str] = None
    doctor_specialization: Optional[str] = None
    clinic_name: Optional[str] = None
    status: str
    patient_consent: bool
    patient_notes: Optional[str] = None
    patient_visible_notes: Optional[str] = None
    recommended_action: Optional[str] = None
    reviewed_at: Optional[str] = None
    created_at: str
    updated_at: str
    assessment: Optional[SkinAssessmentDetail] = None


class DoctorReviewUpdateInput(BaseModel):
    """
    Payload for a doctor updating their professional clinical review.
    Does NOT overwrite AI predictions or deterministic safety outputs.
    """
    status: Optional[ReviewStatus] = Field(None, description="Updated review status")
    professional_notes: Optional[str] = Field(None, max_length=5000, description="Private internal clinical notes (not visible to patient)")
    patient_visible_notes: Optional[str] = Field(None, max_length=5000, description="Clinical feedback and instructions visible to the patient")
    recommended_action: Optional[str] = Field(None, max_length=1000, description="Recommended next clinical steps (e.g., In-person biopsy, follow-up in 4 weeks)")
    doctor_override_triage: Optional[str] = Field(None, description="Doctor clinical override triage category if applicable")


class DoctorReviewItemSummary(BaseModel):
    """
    Summary item for a clinician's pending review queue.
    """
    id: str
    assessment_id: str
    patient_id: str
    patient_name: Optional[str] = None
    status: str
    patient_consent: bool
    patient_notes: Optional[str] = None
    triage_status: str
    is_urgent: bool
    red_flag_triggered: bool
    ai_prediction: Optional[str] = None
    ai_confidence: Optional[float] = None
    created_at: str
    reviewed_at: Optional[str] = None


class DoctorReviewDetailResponse(BaseModel):
    """
    Comprehensive record provided to the authorized doctor when opening a referral.
    Explicitly distinguishes between AI inference, safety engine triage, and clinician review.
    """
    id: str
    assessment_id: str
    patient_id: str
    patient_name: Optional[str] = None
    patient_gender: Optional[str] = None
    patient_dob: Optional[str] = None
    status: str
    patient_consent: bool
    patient_notes: Optional[str] = None
    professional_notes: Optional[str] = None
    patient_visible_notes: Optional[str] = None
    recommended_action: Optional[str] = None
    doctor_override_triage: Optional[str] = None
    reviewed_at: Optional[str] = None
    created_at: str
    updated_at: str
    
    # Nested clinical contexts
    assessment: SkinAssessmentDetail
    ai_screening: Optional[ModelPredictionDetail] = None
    safety_triage: AssessmentSafetySummary
    prominent_red_flags: List[str] = []
    is_urgent_or_emergency: bool = False
    
    disclaimer: str = (
        "CLINICAL NOTICE: The AI screening and safety triage outputs are advisory tools. "
        "They do not replace your independent clinical judgment."
    )
