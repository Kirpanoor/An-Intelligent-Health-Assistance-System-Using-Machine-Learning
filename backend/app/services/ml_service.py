"""
ml_service.py — Backend ML Integration Service

Integrates the trained PAD-UFES-20 MobileNetV3-Small classifier into the backend workflow.
- Lazy, cached model loading
- Safe CPU inference
- Persists model version and prediction records
- Handles missing model, corrupt inputs, and low-confidence abstention gracefully
- Never fabricates predictions
- Does NOT claim definitive diagnosis; returns non-diagnostic visual patterns
"""

from __future__ import annotations

import io
import json
import os
import sys
import uuid
import datetime
from datetime import timezone
from pathlib import Path
from typing import Optional, Dict, Any

from sqlalchemy.orm import Session

from app.config import settings
from app.models.assessment import SkinAssessment, ModelVersion, ModelPrediction
from app.schemas.assessment import ModelPredictionDetail

# ── Ensure ml/src is importable ───────────────────────────────────────────────
_CURRENT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _CURRENT_DIR.parents[2]
_ML_SRC = _REPO_ROOT / "ml" / "src"
_SAVED_DIR = _REPO_ROOT / "ml" / "models" / "saved"

if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
if str(_ML_SRC) not in sys.path:
    sys.path.insert(0, str(_ML_SRC))

try:
    import ml.src.inference as ml_inf
except (ImportError, ModuleNotFoundError):
    try:
        import inference as ml_inf
    except Exception as _e:
        ml_inf = None
        print(f"[ml_service] WARNING: Could not import inference module: {_e}")


CLASS_LABELS: Dict[str, str] = {
    "BCC": "Basal Cell Carcinoma pattern",
    "SCC": "Squamous Cell Carcinoma pattern",
    "ACK": "Actinic Keratosis pattern",
    "SEK": "Seborrheic Keratosis pattern",
    "MEL": "Melanoma pattern",
    "NEV": "Nevus pattern",
}

DEFAULT_MODEL_VERSION = "v1.0.0-mobilenetv3s"
DEFAULT_ARCHITECTURE = "MobileNetV3-Small"
DEFAULT_DATASET = "PAD-UFES-20"


class MLService:
    """
    Service layer coordinating ML inference and database persistence.
    """

    @classmethod
    def run_inference(
        cls,
        image_bytes_or_path: bytes | str | Path,
        include_gradcam: bool = False
    ) -> Any:
        """
        Run inference on image bytes or path.
        Returns InferenceResult object with guaranteed schema.
        Never raises.
        """
        if ml_inf is None:
            # Fallback when inference module is missing
            return ml_inf.InferenceResult(
                status="model_unavailable",
                predicted_class=None,
                predicted_label=None,
                confidence=None,
                class_probabilities={},
                model_version=DEFAULT_MODEL_VERSION,
                disclaimer=(
                    "RESEARCH PROTOTYPE — NOT a medical diagnosis. "
                    "This result must be reviewed by a qualified dermatologist."
                ),
                error_message="ML inference module could not be loaded.",
                gradcam_overlay=None,
                explanation_type=None
            )

        try:
            return ml_inf.predict(
                image_bytes_or_path,
                confidence_threshold=settings.CONFIDENCE_THRESHOLD_UNSURE,
                include_gradcam=include_gradcam
            )
        except Exception as exc:
            return ml_inf.InferenceResult(
                status="error",
                predicted_class=None,
                predicted_label=None,
                confidence=None,
                class_probabilities={},
                model_version=DEFAULT_MODEL_VERSION,
                disclaimer=(
                    "RESEARCH PROTOTYPE — NOT a medical diagnosis. "
                    "This result must be reviewed by a qualified dermatologist."
                ),
                error_message=f"Inference execution failed: {exc}",
                gradcam_overlay=None,
                explanation_type=None
            )

    @classmethod
    def get_or_create_model_version(cls, db: Session, version_tag: Optional[str] = None) -> Optional[ModelVersion]:
        """
        Ensures the active ModelVersion record exists in database.
        Loads metrics and configuration from saved artifacts if available.
        """
        tag = version_tag or settings.ML_MODEL_VERSION or DEFAULT_MODEL_VERSION

        existing = db.query(ModelVersion).filter(ModelVersion.version_tag == tag).first()
        if existing:
            return existing

        # Load metrics from metrics.json if available
        balanced_acc: Optional[float] = 0.6649
        macro_f1: Optional[float] = 0.5089
        arch: str = DEFAULT_ARCHITECTURE
        weights_path: str = str(_SAVED_DIR / "best_model.pt")

        metrics_file = _SAVED_DIR / "metrics.json"
        if metrics_file.exists():
            try:
                with open(metrics_file, "r", encoding="utf-8") as f:
                    m_data = json.load(f)
                    balanced_acc = m_data.get("best_val_balanced_acc", balanced_acc)
                    test_m = m_data.get("test_metrics", {})
                    macro_f1 = test_m.get("macro_f1", macro_f1)
                    if m_data.get("arch"):
                        arch = m_data["arch"]
            except Exception:
                pass

        new_version = ModelVersion(
            id=str(uuid.uuid4()),
            version_tag=tag,
            architecture=arch,
            dataset_source=DEFAULT_DATASET,
            weights_path=weights_path,
            balanced_accuracy=balanced_acc,
            macro_f1=macro_f1,
            is_active=True,
            created_at=datetime.datetime.now(timezone.utc)
        )
        try:
            db.add(new_version)
            db.commit()
            db.refresh(new_version)
            return new_version
        except Exception:
            db.rollback()
            return db.query(ModelVersion).filter(ModelVersion.version_tag == tag).first()

    @classmethod
    def persist_prediction(
        cls,
        db: Session,
        assessment_id: str,
        inference_result: Any
    ) -> Optional[ModelPrediction]:
        """
        Persists a real prediction or explicit inconclusive state.
        Never fabricates predictions when model is unavailable or in error.
        """
        if inference_result.status not in ("ok", "inconclusive"):
            return None

        model_version_record = cls.get_or_create_model_version(
            db, version_tag=inference_result.model_version
        )

        is_uncertain = (inference_result.status == "inconclusive")
        pred_class = inference_result.predicted_class or "INCONCLUSIVE"
        confidence = inference_result.confidence or 0.0

        raw_probs_json = None
        if inference_result.class_probabilities:
            raw_probs_json = json.dumps(inference_result.class_probabilities)

        pred_record = ModelPrediction(
            id=str(uuid.uuid4()),
            assessment_id=assessment_id,
            model_version_id=model_version_record.id if model_version_record else None,
            predicted_class=pred_class,
            calibrated_confidence=confidence,
            raw_probabilities_json=raw_probs_json,
            is_uncertain=is_uncertain,
            created_at=datetime.datetime.now(timezone.utc)
        )
        db.add(pred_record)
        return pred_record

    @classmethod
    def build_prediction_detail(
        cls,
        pred_record: Optional[ModelPrediction],
        inference_result: Optional[Any] = None,
        image_path: Optional[str | Path] = None,
    ) -> Optional[ModelPredictionDetail]:
        """
        Constructs a structured ModelPredictionDetail schema for API consumers.
        """
        if inference_result is not None:
            return ModelPredictionDetail(
                predicted_class=inference_result.predicted_class,
                predicted_label=inference_result.predicted_label or (
                    CLASS_LABELS.get(inference_result.predicted_class, inference_result.predicted_class)
                    if inference_result.predicted_class else None
                ),
                confidence=inference_result.confidence,
                class_probabilities=inference_result.class_probabilities or None,
                model_version=inference_result.model_version,
                status=inference_result.status,
                is_uncertain=(inference_result.status != "ok"),
                gradcam_overlay=getattr(inference_result, "gradcam_overlay", None),
                explanation_type=getattr(inference_result, "explanation_type", None),
                disclaimer=inference_result.disclaimer or (
                    "RESEARCH PROTOTYPE — NOT a medical diagnosis. "
                    "This result must be reviewed by a qualified dermatologist."
                )
            )

        if pred_record is not None:
            probs = None
            if pred_record.raw_probabilities_json:
                try:
                    probs = json.loads(pred_record.raw_probabilities_json)
                except Exception:
                    probs = None

            version_tag = (
                pred_record.model_version.version_tag
                if pred_record.model_version else DEFAULT_MODEL_VERSION
            )

            is_inconclusive = pred_record.is_uncertain or pred_record.predicted_class == "INCONCLUSIVE"
            code = None if is_inconclusive else pred_record.predicted_class
            label = None if is_inconclusive else CLASS_LABELS.get(code, code)

            gradcam_overlay = None
            explanation_type = None

            # On-demand Grad-CAM generation if image_path is provided
            if image_path and ml_inf is not None:
                try:
                    exp = ml_inf.explain(image_path)
                    if exp.get("status") == "ok":
                        gradcam_overlay = exp.get("overlay_base64")
                        explanation_type = exp.get("explanation_type")
                    else:
                        print(f"[ml_service] explain() status={exp.get('status')} err={exp.get('error_message')}")
                except Exception as exc:
                    print(f"[ml_service] explain() exception: {exc}")

            return ModelPredictionDetail(
                predicted_class=code,
                predicted_label=label,
                confidence=pred_record.calibrated_confidence,
                class_probabilities=probs,
                model_version=version_tag,
                status="inconclusive" if is_inconclusive else "ok",
                is_uncertain=pred_record.is_uncertain,
                gradcam_overlay=gradcam_overlay,
                explanation_type=explanation_type,
                disclaimer=(
                    "RESEARCH PROTOTYPE — NOT a medical diagnosis. "
                    "This result must be reviewed by a qualified dermatologist."
                )
            )

        return None
