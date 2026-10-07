"""
SQLAlchemy Entity Models for Intelligent Health Assistance System.
All 19 core entities are exported here for clean imports and database metadata binding.
"""

from app.models.user import (
    UserRole,
    User,
    PatientProfile,
    DoctorProfile,
    AdminProfile,
)
from app.models.consent import (
    ConsentType,
    Consent,
)
from app.models.assessment import (
    SkinAssessment,
    AssessmentImage,
    SymptomResponse,
    ModelVersion,
    ModelPrediction,
    ExplainabilityResult,
)
from app.models.clinical import (
    Medication,
    MedicationLog,
    Referral,
    Appointment,
    Message,
    HealthcareService,
    Notification,
)
from app.models.audit import AuditLog

__all__ = [
    "UserRole",
    "User",
    "PatientProfile",
    "DoctorProfile",
    "AdminProfile",
    "ConsentType",
    "Consent",
    "SkinAssessment",
    "AssessmentImage",
    "SymptomResponse",
    "ModelVersion",
    "ModelPrediction",
    "ExplainabilityResult",
    "Medication",
    "MedicationLog",
    "Referral",
    "Appointment",
    "Message",
    "HealthcareService",
    "Notification",
    "AuditLog",
]
