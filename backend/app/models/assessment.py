import uuid
import datetime
from datetime import timezone
from sqlalchemy import Column, String, Boolean, Integer, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(timezone.utc)


class SkinAssessment(Base):
    """
    Primary skin assessment session record linking patient, images, symptoms, and outcomes.
    """
    __tablename__ = "skin_assessments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    patient_id = Column(String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False)
    triage_status = Column(String(50), nullable=False, default="ROUTINE_CONSULTATION")
    is_uncertain = Column(Boolean, default=True, nullable=False)
    abstention_reason = Column(Text, nullable=True)
    safety_notes = Column(Text, nullable=True)
    clinical_disclaimer = Column(
        Text,
        default="This is an educational triage estimation and not a definitive medical diagnosis. Consult a doctor.",
        nullable=False
    )
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    patient = relationship("PatientProfile", back_populates="assessments")
    images = relationship("AssessmentImage", back_populates="assessment", cascade="all, delete-orphan")
    symptoms = relationship("SymptomResponse", back_populates="assessment", uselist=False, cascade="all, delete-orphan")
    predictions = relationship("ModelPrediction", back_populates="assessment", cascade="all, delete-orphan")
    explainability = relationship("ExplainabilityResult", back_populates="assessment", cascade="all, delete-orphan")
    referrals = relationship("Referral", back_populates="assessment", cascade="all, delete-orphan")


class AssessmentImage(Base):
    """
    Uploaded or camera-captured clinical smartphone images.
    """
    __tablename__ = "assessment_images"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    assessment_id = Column(String(36), ForeignKey("skin_assessments.id", ondelete="CASCADE"), nullable=False)
    image_path = Column(String(512), nullable=False)
    file_hash_md5 = Column(String(64), nullable=True)
    blur_score = Column(Float, nullable=True)
    illumination_mean = Column(Float, nullable=True)
    quality_passed = Column(Boolean, default=True, nullable=False)
    quality_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    assessment = relationship("SkinAssessment", back_populates="images")


class SymptomResponse(Base):
    """
    Structured adaptive questionnaire answers stored alongside the assessment.
    """
    __tablename__ = "symptom_responses"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    assessment_id = Column(String(36), ForeignKey("skin_assessments.id", ondelete="CASCADE"), unique=True, nullable=False)
    duration_weeks = Column(Integer, nullable=True)
    duration_not_sure = Column(Boolean, default=False, nullable=False)
    itching = Column(String(20), default="NOT_SURE", nullable=False)
    pain_score = Column(Integer, default=0, nullable=False)
    pain_not_sure = Column(Boolean, default=False, nullable=False)
    spontaneous_bleeding = Column(String(20), default="NOT_SURE", nullable=False)
    rapid_growth_or_change = Column(String(20), default="NOT_SURE", nullable=False)
    elevation_change = Column(String(20), default="NOT_SURE", nullable=False)
    additional_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    assessment = relationship("SkinAssessment", back_populates="symptoms")


class ModelVersion(Base):
    """
    Registry for trained ML checkpoints, architectures, and evaluation metadata.
    """
    __tablename__ = "model_versions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    version_tag = Column(String(100), unique=True, nullable=False)  # e.g., 'v0.1.0-baseline'
    architecture = Column(String(100), nullable=False)              # e.g., 'EfficientNet-B0'
    dataset_source = Column(String(100), nullable=False)            # e.g., 'PAD-UFES-20'
    weights_path = Column(String(512), nullable=True)
    balanced_accuracy = Column(Float, nullable=True)
    macro_f1 = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    predictions = relationship("ModelPrediction", back_populates="model_version")


class ModelPrediction(Base):
    """
    Inference results produced by the ML model.
    """
    __tablename__ = "model_predictions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    assessment_id = Column(String(36), ForeignKey("skin_assessments.id", ondelete="CASCADE"), nullable=False)
    model_version_id = Column(String(36), ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True)
    predicted_class = Column(String(100), nullable=False)
    calibrated_confidence = Column(Float, nullable=False)
    raw_probabilities_json = Column(Text, nullable=True)
    is_uncertain = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    assessment = relationship("SkinAssessment", back_populates="predictions")
    model_version = relationship("ModelVersion", back_populates="predictions")


class ExplainabilityResult(Base):
    """
    XAI heatmaps (e.g. Grad-CAM) associated with an assessment.
    """
    __tablename__ = "explainability_results"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    assessment_id = Column(String(36), ForeignKey("skin_assessments.id", ondelete="CASCADE"), nullable=False)
    method_name = Column(String(50), default="Grad-CAM", nullable=False)
    heatmap_image_path = Column(String(512), nullable=False)
    target_layer = Column(String(100), nullable=True)
    disclaimer = Column(
        Text,
        default="Visualized Region of Model Attention — Not Definitive Pathology",
        nullable=False
    )
    created_at = Column(DateTime, default=utc_now, nullable=False)

    # Relationships
    assessment = relationship("SkinAssessment", back_populates="explainability")
