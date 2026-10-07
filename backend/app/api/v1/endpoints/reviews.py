"""
Doctor Review and Clinical Referral Endpoints.

Patient Endpoints (prefix: /api/v1/reviews):
  - POST /api/v1/reviews/share        — Share an owned assessment with a clinician with explicit consent
  - GET  /api/v1/reviews/my-requests  — List all review requests created by the patient
  - GET  /api/v1/reviews/{request_id} — Retrieve review status and patient-visible notes for a specific request
  - GET  /api/v1/reviews/doctors      — Directory of active verified doctors for sharing selection

Doctor Endpoints (prefix: /api/v1/doctor/reviews):
  - GET        /api/v1/doctor/reviews              — List all review requests assigned to authenticated doctor
  - GET        /api/v1/doctor/reviews/{request_id} — Retrieve complete shared clinical assessment context
  - POST/PATCH /api/v1/doctor/reviews/{request_id} — Submit or update professional clinical review notes/status
"""

import json
import datetime
from datetime import timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_patient, require_doctor, get_current_active_user
from app.models.user import User, DoctorProfile, PatientProfile, UserRole
from app.models.assessment import SkinAssessment
from app.models.clinical import Referral
from app.models.consent import Consent, ConsentType
from app.models.audit import AuditLog
from app.schemas.review import (
    ReviewStatus,
    ShareAssessmentRequest,
    DoctorSummaryResponse,
    PatientReviewRequestSummary,
    PatientReviewRequestDetail,
    DoctorReviewUpdateInput,
    DoctorReviewItemSummary,
    DoctorReviewDetailResponse,
)
from app.services.review_service import (
    build_patient_review_summary,
    build_patient_review_detail,
    build_doctor_review_summary,
    build_doctor_review_detail,
)

patient_router = APIRouter()
doctor_router = APIRouter()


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
    """Best-effort immutable audit log recorder."""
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


# ═════════════════════════════════════════════════════════════════════════════════
# 1. PATIENT ENDPOINTS (/api/v1/reviews)
# ═════════════════════════════════════════════════════════════════════════════════

@patient_router.get(
    "/doctors",
    response_model=List[DoctorSummaryResponse],
    summary="List available clinicians for referral and record sharing",
)
def get_available_doctors(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Returns verified active doctors that patients can select to share assessments with.
    Only active and admin-verified clinicians appear in the referral directory.
    """
    doctors = (
        db.query(DoctorProfile)
        .join(User, DoctorProfile.user_id == User.id)
        .filter(
            User.is_active == True,
            DoctorProfile.is_verified_by_admin == True,
        )
        .all()
    )

    results = []
    for doc in doctors:
        results.append(
            DoctorSummaryResponse(
                id=doc.id,
                user_id=doc.user_id,
                full_name=doc.user.full_name if doc.user else "Dr. Clinician",
                specialization=doc.specialization or "Dermatology",
                clinic_name=doc.clinic_name,
                clinic_address=doc.clinic_address,
                is_verified=doc.is_verified_by_admin,
            )
        )
    return results


@patient_router.post(
    "/share",
    response_model=PatientReviewRequestDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Share an assessment with a doctor with explicit patient consent",
)
def share_assessment_with_doctor(
    payload: ShareAssessmentRequest,
    request: Request,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    """
    Creates a new clinical review / referral request.
    Verifies:
      - Authenticated user is the patient owning the assessment.
      - Explicit patient consent is confirmed.
      - Assessment exists and belongs to the patient.
      - Doctor exists and has active doctor profile.
      - Prevents conflicting duplicate pending referrals.
    """
    if not payload.patient_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit patient consent is required to share health records with a doctor.",
        )

    patient_profile = current_user.patient_profile
    if not patient_profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient profile required to share assessments.",
        )

    # 1. Verify assessment exists and ownership
    assessment = db.query(SkinAssessment).filter(SkinAssessment.id == payload.assessment_id).first()
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skin assessment record not found.",
        )

    if assessment.patient_id != patient_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You can only share assessments that you own.",
        )

    # 2. Verify target doctor exists
    doctor = (
        db.query(DoctorProfile)
        .filter(
            (DoctorProfile.id == payload.doctor_id) | (DoctorProfile.user_id == payload.doctor_id)
        )
        .first()
    )
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Designated doctor profile not found.",
        )

    # 3. Check for existing active referral with the same doctor
    existing_referral = (
        db.query(Referral)
        .filter(
            Referral.assessment_id == assessment.id,
            Referral.doctor_id == doctor.id,
            Referral.status.in_([ReviewStatus.PENDING.value, ReviewStatus.IN_REVIEW.value]),
        )
        .first()
    )
    if existing_referral:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This assessment is already shared and currently awaiting review with this doctor.",
        )

    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    # 4. Create explicit consent record
    consent = Consent(
        patient_id=patient_profile.id,
        doctor_id=doctor.id,
        consent_type=ConsentType.REFERRAL_SHARING.value,
        is_granted=True,
        ip_address=ip,
        notes=f"Patient consented to share assessment {assessment.id} with Dr. {doctor.user.full_name if doctor.user else doctor.id}",
    )
    db.add(consent)

    # 5. Create referral record
    referral = Referral(
        assessment_id=assessment.id,
        patient_id=patient_profile.id,
        doctor_id=doctor.id,
        status=ReviewStatus.PENDING.value,
        patient_consent=True,
        patient_notes=payload.patient_notes,
    )
    db.add(referral)
    db.commit()
    db.refresh(referral)

    # 6. Audit trail
    _log_audit(
        db,
        action_type="ASSESSMENT_SHARED",
        user_id=current_user.id,
        resource_type="Referral",
        resource_id=referral.id,
        details={
            "assessment_id": assessment.id,
            "doctor_id": doctor.id,
            "patient_id": patient_profile.id,
            "consent_granted": True,
        },
        ip_address=ip,
        user_agent=ua,
    )

    return build_patient_review_detail(referral, db)


@patient_router.get(
    "/my-requests",
    response_model=List[PatientReviewRequestSummary],
    summary="List all referral and review requests created by the authenticated patient",
)
def list_patient_review_requests(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    """
    Returns only the review requests owned by the authenticated patient.
    """
    patient_profile = current_user.patient_profile
    if not patient_profile:
        return []

    referrals = (
        db.query(Referral)
        .filter(Referral.patient_id == patient_profile.id)
        .order_by(Referral.created_at.desc())
        .all()
    )

    return [build_patient_review_summary(ref, db) for ref in referrals]


@patient_router.get(
    "/{request_id}",
    response_model=PatientReviewRequestDetail,
    summary="Retrieve review status and patient-visible notes for a specific referral",
)
def get_patient_review_detail(
    request_id: str,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    """
    Returns full details of an authorized referral for the patient.
    Strictly excludes internal/private doctor notes.
    """
    patient_profile = current_user.patient_profile
    if not patient_profile:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient profile required.")

    referral = db.query(Referral).filter(Referral.id == request_id).first()
    if not referral:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referral request not found.")

    if referral.patient_id != patient_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You can only view your own referral requests.",
        )

    return build_patient_review_detail(referral, db)


# ═════════════════════════════════════════════════════════════════════════════════
# 2. DOCTOR ENDPOINTS (/api/v1/doctor/reviews)
# ═════════════════════════════════════════════════════════════════════════════════

@doctor_router.get(
    "",
    response_model=List[DoctorReviewItemSummary],
    summary="Retrieve all review requests assigned/shared to the authenticated doctor",
)
@doctor_router.get(
    "/",
    response_model=List[DoctorReviewItemSummary],
    include_in_schema=False,
)
def list_doctor_review_requests(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    """
    Returns only the review requests explicitly shared with the authenticated doctor.
    Doctors cannot view assessments from unshared patients or other doctors' queues.
    """
    doctor_profile = current_user.doctor_profile
    if not doctor_profile:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Doctor profile required.")

    referrals = (
        db.query(Referral)
        .filter(Referral.doctor_id == doctor_profile.id)
        .order_by(Referral.created_at.desc())
        .all()
    )

    return [build_doctor_review_summary(ref, db) for ref in referrals]


@doctor_router.get(
    "/{request_id}",
    response_model=DoctorReviewDetailResponse,
    summary="Retrieve shared clinical assessment data for professional review",
)
def get_doctor_review_request(
    request_id: str,
    request: Request,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    """
    Retrieves full shared assessment, images, symptoms, AI screening predictions,
    and safety engine results for the assigned doctor.
    """
    doctor_profile = current_user.doctor_profile
    if not doctor_profile:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Doctor profile required.")

    referral = db.query(Referral).filter(Referral.id == request_id).first()
    if not referral:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referral request not found.")

    if referral.doctor_id != doctor_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You are not authorized to view this referral request.",
        )

    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    # Audit logging for doctor viewing a shared clinical record
    _log_audit(
        db,
        action_type="DOCTOR_VIEWED_ASSESSMENT",
        user_id=current_user.id,
        resource_type="Referral",
        resource_id=referral.id,
        details={"assessment_id": referral.assessment_id, "doctor_id": doctor_profile.id},
        ip_address=ip,
        user_agent=ua,
    )

    return build_doctor_review_detail(referral, db)


@doctor_router.post(
    "/{request_id}",
    response_model=DoctorReviewDetailResponse,
    summary="Submit or update professional clinical review (POST)",
)
@doctor_router.patch(
    "/{request_id}",
    response_model=DoctorReviewDetailResponse,
    summary="Submit or update professional clinical review (PATCH)",
)
def update_doctor_review(
    request_id: str,
    payload: DoctorReviewUpdateInput,
    request: Request,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    """
    Submits or updates the doctor's professional clinical notes and status.
    Maintains strict separation:
      - Never overwrites ModelPrediction or AI confidence.
      - Never modifies original safety-engine results on SkinAssessment.
      - Keeps private professional notes separate from patient-visible notes.
    """
    doctor_profile = current_user.doctor_profile
    if not doctor_profile:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Doctor profile required.")

    referral = db.query(Referral).filter(Referral.id == request_id).first()
    if not referral:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referral request not found.")

    if referral.doctor_id != doctor_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You cannot modify another doctor's review request.",
        )

    # Apply updates
    if payload.status is not None:
        referral.status = payload.status.value
    elif referral.status == ReviewStatus.PENDING.value:
        # If doctor submitted notes without explicit status, default to REVIEWED
        referral.status = ReviewStatus.REVIEWED.value

    if payload.professional_notes is not None:
        referral.professional_notes = payload.professional_notes

    if payload.patient_visible_notes is not None:
        referral.patient_visible_notes = payload.patient_visible_notes
        referral.doctor_review_notes = payload.patient_visible_notes  # sync legacy field

    if payload.recommended_action is not None:
        referral.recommended_action = payload.recommended_action

    if payload.doctor_override_triage is not None:
        referral.doctor_override_triage = payload.doctor_override_triage

    now = datetime.datetime.now(timezone.utc)
    referral.reviewed_at = now
    referral.updated_at = now

    db.commit()
    db.refresh(referral)

    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    # Audit logging for doctor review submission
    _log_audit(
        db,
        action_type="DOCTOR_SUBMITTED_REVIEW",
        user_id=current_user.id,
        resource_type="Referral",
        resource_id=referral.id,
        details={
            "assessment_id": referral.assessment_id,
            "doctor_id": doctor_profile.id,
            "status": referral.status,
            "has_override": bool(referral.doctor_override_triage),
        },
        ip_address=ip,
        user_agent=ua,
    )

    return build_doctor_review_detail(referral, db)
