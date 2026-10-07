import uuid
import datetime
from datetime import timezone
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(timezone.utc)


class Medication(Base):
    """
    Patient prescribed or self-reported medication schedule.
    """
    __tablename__ = "medications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    patient_id = Column(String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    dosage = Column(String(100), nullable=False)
    frequency = Column(String(100), nullable=False)  # e.g., "Once daily"
    instructions = Column(Text, nullable=True)        # e.g., "Take with food"
    start_date = Column(String(20), nullable=True)
    end_date = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    patient = relationship("PatientProfile", back_populates="medications")
    logs = relationship("MedicationLog", back_populates="medication", cascade="all, delete-orphan")


class MedicationLog(Base):
    """
    Daily adherence tracking log entries for medications.
    """
    __tablename__ = "medication_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    medication_id = Column(String(36), ForeignKey("medications.id", ondelete="CASCADE"), nullable=False)
    scheduled_time = Column(DateTime, nullable=False)
    actual_time = Column(DateTime, nullable=True)
    status = Column(String(20), nullable=False)  # TAKEN, SKIPPED, DELAYED
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    medication = relationship("Medication", back_populates="logs")


class Referral(Base):
    """
    Patient-consented referral sharing of an assessment with a doctor.
    Supports secure separation of AI estimation and clinical review notes.
    """
    __tablename__ = "referrals"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    assessment_id = Column(String(36), ForeignKey("skin_assessments.id", ondelete="CASCADE"), nullable=False)
    patient_id = Column(String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False)
    doctor_id = Column(String(36), ForeignKey("doctor_profiles.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(50), default="PENDING", nullable=False)  # PENDING, IN_REVIEW, REVIEWED, FOLLOW_UP_REQUIRED, INFORMATION_REQUESTED, CANCELLED
    patient_consent = Column(Boolean, default=True, nullable=False)
    patient_notes = Column(Text, nullable=True)
    doctor_review_notes = Column(Text, nullable=True)
    professional_notes = Column(Text, nullable=True)     # Doctor internal/private clinical notes
    patient_visible_notes = Column(Text, nullable=True)  # Doctor notes/instructions visible to the patient
    recommended_action = Column(Text, nullable=True)     # Clinical follow-up recommendations
    doctor_override_triage = Column(String(50), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    assessment = relationship("SkinAssessment", back_populates="referrals")
    patient = relationship("PatientProfile", back_populates="referrals")
    doctor = relationship("DoctorProfile", back_populates="referrals")



class Appointment(Base):
    """
    Clinical appointment records between patient and doctor.
    """
    __tablename__ = "appointments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    patient_id = Column(String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False)
    doctor_id = Column(String(36), ForeignKey("doctor_profiles.id", ondelete="CASCADE"), nullable=False)
    scheduled_datetime = Column(DateTime, nullable=False)
    status = Column(String(50), default="REQUESTED", nullable=False)  # REQUESTED, CONFIRMED, CANCELLED, COMPLETED
    purpose = Column(String(255), nullable=True)
    clinic_location = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    patient = relationship("PatientProfile", back_populates="appointments")
    doctor = relationship("DoctorProfile", back_populates="appointments")


class Message(Base):
    """
    Secure communication exchange between patients and verified clinicians.
    """
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    sender_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    recipient_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    referral_id = Column(String(36), ForeignKey("referrals.id", ondelete="SET NULL"), nullable=True)
    content = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    sent_at = Column(DateTime, default=utc_now, nullable=False)


class HealthcareService(Base):
    """
    Directory of affiliated clinics, diagnostic labs, and pharmacies.
    """
    __tablename__ = "healthcare_services"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False)
    service_type = Column(String(50), nullable=False)  # CLINIC, HOSPITAL, PHARMACY, DIAGNOSTIC_CENTER
    address = Column(Text, nullable=False)
    phone = Column(String(50), nullable=True)
    contact_email = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_demo = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)


class Notification(Base):
    """
    In-app alerts and notifications for patients and doctors.
    """
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(50), default="INFO", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)
