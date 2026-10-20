"""
inference.py  —  Skin Lesion Inference Module

Public API:
    predict(image_path_or_bytes) -> InferenceResult

This module is intentionally INDEPENDENT from the deterministic Safety Engine.
The safety engine always has override authority over any ML result.

IMPORTANT SAFETY NOTICE
─────────────────────────────────────────────────────────────────────────────
This classifier is a RESEARCH PROTOTYPE trained on PAD-UFES-20.
  • Output is NOT a medical diagnosis.
  • No disease-risk percentages are returned.
  • Low-confidence predictions return status="inconclusive".
  • The safety engine must always be consulted alongside ML output.
  • Never use this module alone for clinical decisions.
─────────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import io
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

import numpy as np
import torch
import gc

# Ensure strict single-thread tensor operations for 512MB RAM stability
torch.set_num_threads(1)
try:
    torch.set_num_interop_threads(1)
except RuntimeError:
    pass

# ── Project paths ─────────────────────────────────────────────────────────────
_ML_SRC   = Path(__file__).resolve().parent
_REPO     = _ML_SRC.parents[1]
_SAVED    = _REPO / "ml" / "models" / "saved"

# Lazy imports to avoid hard dependency at module load time
_model_cache: Optional[torch.nn.Module] = None
_model_meta:  Optional[dict] = None

# ──────────────────────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────────────────────
CHECKPOINT_PATH     = _SAVED / "best_model.pt"
CLASS_NAMES_PATH    = _SAVED / "class_names.json"
DEFAULT_ARCH        = "mobilenet_v3_small"
NUM_CLASSES         = 6
CLASS_NAMES         = ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]

# Full human-readable labels (never claim diagnosis)
CLASS_LABELS = {
    "BCC": "Basal Cell Carcinoma pattern",
    "SCC": "Squamous Cell Carcinoma pattern",
    "ACK": "Actinic Keratosis pattern",
    "SEK": "Seborrheic Keratosis pattern",
    "MEL": "Melanoma pattern",
    "NEV": "Nevus pattern",
}

# Confidence thresholds (mirrors backend/app/config.py values)
CONFIDENCE_HIGH     = 0.85   # high confidence — include prediction in result
CONFIDENCE_MIN      = 0.60   # below this → status = "inconclusive"

# ──────────────────────────────────────────────────────────────────────────────
# Result schema
# ──────────────────────────────────────────────────────────────────────────────
@dataclass
class InferenceResult:
    """
    Structured result from predict(). All fields are serialisation-safe.

    Fields:
        status:              "ok" | "inconclusive" | "model_unavailable" | "error"
        predicted_class:     Short class code e.g. "BCC" (None if inconclusive/error)
        predicted_label:     Human-readable pattern name (None if inconclusive/error)
        confidence:          Softmax probability of predicted class [0..1] or None
        class_probabilities: Dict of {class_code: probability} for all 6 classes
        model_version:       Loaded model version string
        disclaimer:          Always-present safety disclaimer string
        error_message:       Non-None only when status == "error"
    """
    status:              str
    predicted_class:     Optional[str]
    predicted_label:     Optional[str]
    confidence:          Optional[float]
    class_probabilities: dict[str, float]
    model_version:       str
    disclaimer:          str
    error_message:       Optional[str] = None
    gradcam_overlay:     Optional[str] = None
    explanation_type:    Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


_DISCLAIMER = (
    "RESEARCH PROTOTYPE — NOT a medical diagnosis. "
    "This result must be reviewed by a qualified dermatologist. "
    "Do not make clinical decisions based on this output alone."
)

_UNAVAILABLE_RESULT = InferenceResult(
    status="model_unavailable",
    predicted_class=None,
    predicted_label=None,
    confidence=None,
    class_probabilities={},
    model_version="none",
    disclaimer=_DISCLAIMER,
    error_message=(
        "Trained model checkpoint not found. "
        "Run training first: python ml/scripts/train.py"
    ),
)


def _get_class_names() -> list[str]:
    """Load class names from class_names.json if present, else fallback."""
    if CLASS_NAMES_PATH.exists():
        try:
            with open(CLASS_NAMES_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                names = data.get("class_names")
                if isinstance(names, list) and len(names) == NUM_CLASSES:
                    return names
        except Exception:
            pass
    return ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]


# ──────────────────────────────────────────────────────────────────────────────
# Model loading (lazy, cached)
# ──────────────────────────────────────────────────────────────────────────────
def _load_model() -> tuple[Optional[torch.nn.Module], Optional[dict]]:
    """
    Loads the checkpoint lazily and caches it in module globals.
    Returns (None, None) if checkpoint does not exist — never raises.
    """
    global _model_cache, _model_meta, CLASS_NAMES

    if _model_cache is not None:
        return _model_cache, _model_meta

    if not CHECKPOINT_PATH.exists():
        return None, None

    try:
        try:
            from ml.src.model import build_model, load_checkpoint
        except (ImportError, ModuleNotFoundError):
            try:
                from model import build_model, load_checkpoint
            except (ImportError, ModuleNotFoundError):
                import sys
                if str(_ML_SRC) not in sys.path:
                    sys.path.insert(0, str(_ML_SRC))
                from model import build_model, load_checkpoint

        # Load class names from class_names.json if available
        CLASS_NAMES = _get_class_names()

        # Load checkpoint once into memory, initialize architecture, and apply weights
        ckpt = torch.load(CHECKPOINT_PATH, map_location="cpu", weights_only=False)
        arch = ckpt.get("arch", DEFAULT_ARCH)

        model = build_model(arch=arch, num_classes=NUM_CLASSES, pretrained=False)
        model.load_state_dict(ckpt["model_state_dict"])
        model.to("cpu")
        model.eval()

        meta = {k: v for k, v in ckpt.items() if k != "model_state_dict"}
        del ckpt
        gc.collect()

        # Augment meta with training_config if missing version
        if meta and not meta.get("model_version"):
            cfg_path = _SAVED / "training_config.json"
            if cfg_path.exists():
                try:
                    with open(cfg_path, "r", encoding="utf-8") as f:
                        cfg_data = json.load(f)
                        meta["model_version"] = cfg_data.get("model_version", "v1.0.0-mobilenetv3s")
                except Exception:
                    meta["model_version"] = "v1.0.0-mobilenetv3s"

        _model_cache = model
        _model_meta  = meta
        return model, meta

    except Exception as exc:
        print(f"[inference] WARNING: Failed to load model: {exc}")
        return None, None


def _reload_model() -> None:
    """Force reload of cached model (call after training completes)."""
    global _model_cache, _model_meta
    _model_cache = None
    _model_meta  = None


# ──────────────────────────────────────────────────────────────────────────────
# Preprocessing (mirrors val transform from dataset.py without albumentations dep)
# ──────────────────────────────────────────────────────────────────────────────
def _preprocess(image_source: str | Path | bytes | "Image.Image") -> torch.Tensor:
    """
    Loads and preprocesses an image for inference.
    Mirrors the deterministic val/test transform from dataset.py:
      SmallestMaxSize(246) -> CenterCrop(224) -> Normalize(ImageNet stats)

    Args:
        image_source: File path, raw JPEG/PNG bytes, or PIL Image

    Returns:
        (1, 3, 224, 224) float32 tensor
    """
    from PIL import Image
    import torchvision.transforms.functional as TF

    IMAGE_SIZE = 224
    SCALE_SIZE = int(IMAGE_SIZE * 1.1)  # 246 — matches SmallestMaxSize in dataset.py

    MEAN = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
    STD  = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)

    if isinstance(image_source, Image.Image):
        img = image_source.convert("RGB")
    elif isinstance(image_source, (str, Path)):
        img = Image.open(image_source).convert("RGB")
    elif isinstance(image_source, bytes):
        img = Image.open(io.BytesIO(image_source)).convert("RGB")
    else:
        raise TypeError(f"image_source must be path, bytes, or PIL Image, got {type(image_source)}")

    # SmallestMaxSize: scale so shortest edge = SCALE_SIZE
    w, h = img.size
    if w < h:
        new_w = SCALE_SIZE
        new_h = int(h * SCALE_SIZE / w)
    else:
        new_h = SCALE_SIZE
        new_w = int(w * SCALE_SIZE / h)
    img = img.resize((new_w, new_h), Image.BILINEAR)

    # CenterCrop(224)
    img = TF.center_crop(img, IMAGE_SIZE)

    # ToTensor + Normalize
    tensor = TF.to_tensor(img)          # [0,1] float32, shape (3, H, W)
    tensor = (tensor - MEAN) / STD

    return tensor.unsqueeze(0)          # (1, 3, 224, 224)


# ──────────────────────────────────────────────────────────────────────────────
# Public predict function
# ──────────────────────────────────────────────────────────────────────────────
def predict(
    image_source: str | Path | bytes,
    confidence_threshold: float = CONFIDENCE_MIN,
    include_gradcam: bool = False,
    check_domain: bool = False,
) -> InferenceResult:
    """
    Run skin lesion classification on a single image.

    Args:
        image_source:         File path (str/Path) or raw image bytes.
        confidence_threshold: Minimum softmax confidence to return a prediction;
                              below this, status="inconclusive" is returned.
                              Default: 0.60 (matches backend CONFIDENCE_THRESHOLD_UNSURE).
        include_gradcam:      If True, generates Grad-CAM model attention overlay.
        check_domain:         If True, verifies dermal content and in-distribution
                              domain compatibility before classification.

    Returns:
        InferenceResult — always returned, never raises.

    IMPORTANT: This is a RESEARCH PROTOTYPE. Return value is NOT a diagnosis.
    """
    model_version = "none"

    # ── Load model ───────────────────────────────────────────────────────────
    model, meta = _load_model()
    if model is None:
        return _UNAVAILABLE_RESULT

    model_version = meta.get("model_version", "unknown") if meta else "unknown"

    # ── Preprocess ────────────────────────────────────────────────────────────
    try:
        input_tensor = _preprocess(image_source)
    except Exception as exc:
        return InferenceResult(
            status="error",
            predicted_class=None,
            predicted_label=None,
            confidence=None,
            class_probabilities={},
            model_version=model_version,
            disclaimer=_DISCLAIMER,
            error_message=f"Preprocessing failed: {exc}",
        )

    # ── Out-of-Distribution & Skin Lesion Suitability Gate ───────────────────
    if check_domain:
        try:
            try:
                from ml.src.ood_validator import validate_skin_lesion_suitability
            except (ImportError, ModuleNotFoundError):
                from ood_validator import validate_skin_lesion_suitability

            ood_res = validate_skin_lesion_suitability(image_source, model=model)
            if not ood_res.get("suitable", True):
                return InferenceResult(
                    status="inconclusive",
                    predicted_class=None,
                    predicted_label=None,
                    confidence=None,
                    class_probabilities={},
                    model_version=model_version,
                    disclaimer=_DISCLAIMER,
                    error_message=ood_res.get(
                        "message",
                        "Unable to analyze this image. Please upload a clear, close-up photo of one skin spot."
                    ),
                    gradcam_overlay=None,
                    explanation_type=None,
                )
        except Exception:
            pass

    # ── Inference ─────────────────────────────────────────────────────────────
    try:
        with torch.inference_mode():
            logits = model(input_tensor)                    # (1, 6)
            probs  = torch.softmax(logits, dim=1)[0]       # (6,)
    except Exception as exc:
        return InferenceResult(
            status="error",
            predicted_class=None,
            predicted_label=None,
            confidence=None,
            class_probabilities={},
            model_version=model_version,
            disclaimer=_DISCLAIMER,
            error_message=f"Model inference failed: {exc}",
        )
    finally:
        del input_tensor
        gc.collect()

    # ── Build probability dict ────────────────────────────────────────────────
    probs_np = probs.cpu().numpy().astype(float)
    del probs, logits
    gc.collect()
    class_probabilities = {
        name: round(float(p), 4)
        for name, p in zip(CLASS_NAMES, probs_np)
    }

    top_idx        = int(np.argmax(probs_np))
    top_class      = CLASS_NAMES[top_idx]
    top_confidence = float(probs_np[top_idx])

    # ── Optional Grad-CAM overlay ─────────────────────────────────────────────
    gradcam_overlay = None
    explanation_type = None
    if include_gradcam:
        try:
            try:
                from ml.src.gradcam import generate_gradcam_explanation
            except (ImportError, ModuleNotFoundError):
                from gradcam import generate_gradcam_explanation

            cam_res = generate_gradcam_explanation(image_source, target_class_idx=top_idx)
            if cam_res.get("status") == "ok":
                gradcam_overlay = cam_res.get("overlay_base64")
                explanation_type = cam_res.get("explanation_type")
        except Exception:
            pass

    # ── Confidence gate ───────────────────────────────────────────────────────
    if top_confidence < confidence_threshold:
        return InferenceResult(
            status="inconclusive",
            predicted_class=None,
            predicted_label=None,
            confidence=round(top_confidence, 4),
            class_probabilities=class_probabilities,
            model_version=model_version,
            disclaimer=_DISCLAIMER,
            gradcam_overlay=gradcam_overlay,
            explanation_type=explanation_type,
        )

    return InferenceResult(
        status="ok",
        predicted_class=top_class,
        predicted_label=CLASS_LABELS[top_class],
        confidence=round(top_confidence, 4),
        class_probabilities=class_probabilities,
        model_version=model_version,
        disclaimer=_DISCLAIMER,
        gradcam_overlay=gradcam_overlay,
        explanation_type=explanation_type,
    )


def explain(
    image_source: str | Path | bytes,
    target_class_idx: Optional[int] = None,
    alpha: float = 0.45,
) -> dict:
    """
    Generate Grad-CAM model attention visualization for a skin photo.

    Args:
        image_source:     Path, raw bytes, or PIL Image.
        target_class_idx: Optional class index to explain (defaults to predicted top class).
        alpha:            Heatmap overlay blending weight.

    Returns:
        Dict with status, predicted class/label, confidence, overlay_base64 data URI, and disclaimers.
    """
    try:
        from ml.src.gradcam import generate_gradcam_explanation
    except (ImportError, ModuleNotFoundError):
        from gradcam import generate_gradcam_explanation

    return generate_gradcam_explanation(image_source, target_class_idx=target_class_idx, alpha=alpha)


# ──────────────────────────────────────────────────────────────────────────────
# CLI helper (for quick manual verification)
# ──────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python inference.py <image_path>")
        sys.exit(1)

    result = predict(sys.argv[1])
    print(json.dumps(result.to_dict(), indent=2))
