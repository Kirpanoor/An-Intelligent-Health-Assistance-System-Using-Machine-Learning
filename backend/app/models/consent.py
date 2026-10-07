import uuid
import datetime
from datetime import timezone
from enum import Enum
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


class ConsentType(str, Enum):
    """
    Consent category enumeration for healthcare compliance.
    """
    REFERRAL_SHARING = "REFERRAL_SHARING"                # Consent to share record with designated doctor
    RESEARCH_DEIDENTIFIED = "RESEARCH_DEIDENTIFIED"      # Consent for anonymized image retention for ML training
    DATA_PROCESSING = "DATA_PROCESSING"                  # Standard baseline processing consent


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(timezone.utc)


class Consent(Base):
    """
    Patient consent records ensuring clinical privacy and explicit sharing authority.
    """
    __tablename__ = "consents"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    patient_id = Column(String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False)
    doctor_id = Column(String(36), ForeignKey("doctor_profiles.id", ondelete="SET NULL"), nullable=True)
    consent_type = Column(String(50), nullable=False)
    is_granted = Column(Boolean, default=True, nullable=False)
    granted_at = Column(DateTime, default=utc_now, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    ip_address = Column(String(45), nullable=True)
    notes = Column(Text, nullable=True)

    # Relationships
    patient = relationship("PatientProfile", back_populates="consents")
    doctor = relationship("DoctorProfile", back_populates="consents")
