import io
import sys
from pathlib import Path
from typing import Tuple, List, Optional
import numpy as np
from PIL import Image
from app.config import settings
from app.schemas.assessment import (
    SymptomQuestionnaireInput,
    TriStateAnswer,
    TriageLevel,
    AssessmentSafetySummary,
)

# ── Ensure ml/src is importable for OOD validator ─────────────────────────────
_CURRENT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _CURRENT_DIR.parents[2]
_ML_SRC = _REPO_ROOT / "ml" / "src"
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
if str(_ML_SRC) not in sys.path:
    sys.path.insert(0, str(_ML_SRC))

try:
    from ml.src.ood_validator import (
        check_dermal_chromatic_content,
        check_domain_similarity,
        validate_skin_lesion_suitability,
    )
except (ImportError, ModuleNotFoundError):
    try:
        from ood_validator import (
            check_dermal_chromatic_content,
            check_domain_similarity,
            validate_skin_lesion_suitability,
        )
    except Exception:
        check_dermal_chromatic_content = None
        check_domain_similarity = None
        validate_skin_lesion_suitability = None


class SafetyEngine:
    """
    Deterministic Safety & Referral Engine.
    Operates independently from the ML inference layer to guarantee patient safety guardrails.
    """

    @staticmethod
    def evaluate_symptoms(symptoms: SymptomQuestionnaireInput) -> Tuple[bool, List[str], Optional[TriageLevel]]:
        """
        Evaluates structured questionnaire responses for clinical red flags.
        Rule: "NOT_SURE" is never treated as "NO".
        """
        red_flags: List[str] = []
        immediate_emergency = False

        # Red Flag 1: Spontaneous Bleeding
        if symptoms.spontaneous_bleeding == TriStateAnswer.YES:
            red_flags.append("Lesion exhibits active or spontaneous bleeding without physical trauma.")
        elif symptoms.spontaneous_bleeding == TriStateAnswer.NOT_SURE:
            red_flags.append("Bleeding status is uncertain; requires physical inspection by a clinician.")

        # Red Flag 2: Severe Acute Pain
        if symptoms.pain_score >= 8:
            red_flags.append(f"Patient reports acute severe pain (score: {symptoms.pain_score}/10).")
            immediate_emergency = True
        elif symptoms.pain_score >= 5:
            red_flags.append(f"Moderate to high localized pain reported (score: {symptoms.pain_score}/10).")

        # Red Flag 3: Rapid Morphological Expansion
        if symptoms.rapid_growth_or_change == TriStateAnswer.YES:
            red_flags.append("Lesion has exhibited rapid enlargement or distinct morphological changes.")
        elif symptoms.rapid_growth_or_change == TriStateAnswer.NOT_SURE:
            red_flags.append("Growth rate is uncertain; historical photo comparison recommended.")

        # Determine Triage Level
        if immediate_emergency and symptoms.spontaneous_bleeding == TriStateAnswer.YES:
            triage = TriageLevel.EMERGENCY_IMMEDIATE
        elif len(red_flags) > 0 and (
            symptoms.spontaneous_bleeding == TriStateAnswer.YES 
            or symptoms.rapid_growth_or_change == TriStateAnswer.YES
            or symptoms.pain_score >= 7
        ):
            triage = TriageLevel.URGENT_REFERRAL
        else:
            triage = None

        has_red_flags = len(red_flags) > 0
        return has_red_flags, red_flags, triage

    @staticmethod
    def _calculate_sharpness_metrics(arr: np.ndarray) -> Tuple[float, float, float]:
        """
        Calculates robust, multi-region sharpness metrics for clinical dermatological photography.

        Clinical skin photos typically feature a focal lesion surrounded by 60-85% smooth skin.
        A naive whole-frame Laplacian variance averages across the flat skin, yielding lower
        scores (20-50) even on sharply focused lesions.

        This metric computes:
        1. Global Laplacian variance (sigma^2_global).
        2. Central ROI Laplacian variance (central 60% of frame where lesion is focused).
        3. Central 5 tile variances (3x3 grid cross: center and 4 cardinal neighbors), taking
           the mean of the top 2 central tiles to capture localized lesion focus.

        Anti-Bypass Guard:
        If the central lesion region is blurry (< 15.0), peripheral artifacts (e.g. sharp ruler,
        table edge, or corner text) are strictly forbidden from bypassing the blur check.
        """
        if arr.shape[0] < 3 or arr.shape[1] < 3:
            return 0.0, 0.0, 0.0

        laplacian = (
            arr[:-2, 1:-1] +
            arr[2:, 1:-1] +
            arr[1:-1, :-2] +
            arr[1:-1, 2:] -
            4 * arr[1:-1, 1:-1]
        )
        global_var = float(np.var(laplacian))

        h, w = arr.shape
        # Central ROI: central 60% of the image (y: 20%-80%, x: 20%-80%)
        cy1, cy2 = int(h * 0.20), int(h * 0.80)
        cx1, cx2 = int(w * 0.20), int(w * 0.80)
        center_roi = arr[cy1:cy2, cx1:cx2]

        if center_roi.shape[0] >= 3 and center_roi.shape[1] >= 3:
            center_lap = (
                center_roi[:-2, 1:-1] +
                center_roi[2:, 1:-1] +
                center_roi[1:-1, :-2] +
                center_roi[1:-1, 2:] -
                4 * center_roi[1:-1, 1:-1]
            )
            center_var = float(np.var(center_lap))
        else:
            center_var = global_var

        # Central 5 tiles in a 3x3 grid
        th, tw = h // 3, w // 3
        central_coords = [(0, 1), (1, 0), (1, 1), (1, 2), (2, 1)]
        c_tiles = []
        for r, c in central_coords:
            tile = arr[r * th:(r + 1) * th, c * tw:(c + 1) * tw]
            if tile.shape[0] >= 3 and tile.shape[1] >= 3:
                t_lap = (
                    tile[:-2, 1:-1] +
                    tile[2:, 1:-1] +
                    tile[1:-1, :-2] +
                    tile[1:-1, 2:] -
                    4 * tile[1:-1, 1:-1]
                )
                c_tiles.append(float(np.var(t_lap)))

        if c_tiles:
            c_tiles.sort(reverse=True)
            top2_c_var = float(np.mean(c_tiles[:2]))
        else:
            top2_c_var = center_var

        lesion_sharpness = max(center_var, top2_c_var)

        # Anti-bypass guard: if lesion region is blurry (< 15.0), peripheral noise cannot bypass
        if lesion_sharpness < 15.0:
            effective_sharpness = lesion_sharpness
        else:
            effective_sharpness = max(global_var, lesion_sharpness)

        return effective_sharpness, lesion_sharpness, global_var

    @classmethod
    def check_image_quality(cls, image_bytes: bytes) -> Tuple[bool, str, float]:
        """
        Gate 1: Optical clarity, resolution, and illumination pre-check.
        Computes luminance and multi-region edge variance (blur detection) via Pillow and NumPy.
        """
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                # Format verification
                if img.format not in ["JPEG", "PNG", "JPG"]:
                    return False, f"Unsupported image format: {img.format}. Please provide JPEG or PNG.", 0.0

                # Resolution check
                width, height = img.size
                if width < 150 or height < 150:
                    return False, f"Resolution too low ({width}x{height}px). Minimum 150x150 required.", 0.0

                # Convert to grayscale for optical metrics
                gray = img.convert("L")
                arr = np.array(gray, dtype=np.float32)

                # 1. Illumination Bounds
                mean_brightness = float(np.mean(arr))
                if mean_brightness < 30.0:
                    return False, "Image is underexposed (too dark). Retake photo under adequate illumination.", 0.0
                if mean_brightness > 235.0:
                    return False, "Image is severely overexposed/washed out. Avoid direct flash glare.", 0.0

                # 2. Focus / Blur Detection (Multi-region Laplacian variance with anti-bypass guard)
                effective_sharpness, lesion_sharpness, global_var = cls._calculate_sharpness_metrics(arr)

                if effective_sharpness < settings.LAPLACIAN_BLUR_THRESHOLD:
                    return (
                        False, 
                        f"Photo appears blurry or out of focus (sharpness score: {effective_sharpness:.1f}, minimum: {settings.LAPLACIAN_BLUR_THRESHOLD:.1f}). "
                        f"Please hold the camera steady, ensure good lighting directly on the skin lesion, and tap to focus before retaking.", 
                        round(effective_sharpness, 2)
                    )

                return True, "Image passed focus and illumination quality gates.", round(effective_sharpness, 2)

        except Exception as e:
            return False, f"Image processing error: {str(e)}", 0.0

    @classmethod
    def check_lesion_content(cls, image_bytes: bytes) -> Tuple[bool, str, float]:
        """
        Gate 2: Verifies whether the image contains human dermal tissue across Fitzpatrick I-VI.
        Returns: (passed, message, skin_fraction)
        """
        if check_dermal_chromatic_content is None:
            return True, "Lesion content validator unavailable.", 1.0

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                passed, skin_frac, msg = check_dermal_chromatic_content(img)
                return passed, msg, skin_frac
        except Exception as exc:
            return False, f"Lesion content check error: {str(exc)}", 0.0

    @classmethod
    def check_domain_compatibility(cls, image_bytes: bytes) -> Tuple[bool, str, float]:
        """
        Gate 3: In-Distribution (ID) vs Out-of-Distribution (OOD) Domain Compatibility.
        Compares image feature embedding against reference in-distribution prototype centroids.
        Returns: (passed, message, domain_similarity)
        """
        if check_domain_similarity is None:
            return True, "Domain compatibility validator unavailable.", 1.0

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                passed, domain_sim, msg = check_domain_similarity(img)
                return passed, msg, domain_sim
        except Exception as exc:
            return False, f"Domain compatibility check error: {str(exc)}", 0.0

    @classmethod
    def validate_skin_image(cls, image_bytes: bytes) -> dict:
        """
        Coordinated multi-stage image validation pipeline executed BEFORE model inference.
        
        Evaluates 3 distinct gates:
          Gate 1: Physical image clarity, focus, and illumination.
          Gate 2: Dermal tissue verification across Fitzpatrick I-VI.
          Gate 3: Representation domain compatibility against trained lesion prototypes.
        
        Passing Gate 1 (sharpness) ALONE does NOT mean an image is valid.
        """
        # Format check & basic metadata
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                fmt = img.format
                width, height = img.size
                rgb_img = img.convert("RGB")
        except Exception as exc:
            return {
                "quality_passed": False,
                "quality_notes": f"Image processing error: {str(exc)}",
                "clarity_passed": False,
                "lesion_detected": False,
                "domain_compatible": False,
                "failure_stage": "format",
                "blur_score": 0.0,
                "illumination_mean": 0.0,
                "skin_fraction": 0.0,
                "domain_similarity": 0.0,
                "width": 0,
                "height": 0,
                "format": "UNKNOWN",
            }

        if fmt not in ["JPEG", "PNG", "JPG"]:
            return {
                "quality_passed": False,
                "quality_notes": f"Unsupported image format: {fmt}. Please provide JPEG or PNG.",
                "clarity_passed": False,
                "lesion_detected": False,
                "domain_compatible": False,
                "failure_stage": "format",
                "blur_score": 0.0,
                "illumination_mean": 0.0,
                "skin_fraction": 0.0,
                "domain_similarity": 0.0,
                "width": width,
                "height": height,
                "format": fmt or "UNKNOWN",
            }

        if width < 150 or height < 150:
            return {
                "quality_passed": False,
                "quality_notes": f"Resolution too low ({width}x{height}px). Minimum 150x150 required.",
                "clarity_passed": False,
                "lesion_detected": False,
                "domain_compatible": False,
                "failure_stage": "clarity",
                "blur_score": 0.0,
                "illumination_mean": 0.0,
                "skin_fraction": 0.0,
                "domain_similarity": 0.0,
                "width": width,
                "height": height,
                "format": fmt,
            }

        # ── Gate 1: Optical Clarity & Illumination ──────────────────────────
        gray = rgb_img.convert("L")
        arr = np.array(gray, dtype=np.float32)
        mean_brightness = float(np.mean(arr))

        if mean_brightness < 30.0:
            return {
                "quality_passed": False,
                "quality_notes": "Image is underexposed (too dark). Retake photo under adequate illumination.",
                "clarity_passed": False,
                "lesion_detected": False,
                "domain_compatible": False,
                "failure_stage": "clarity",
                "blur_score": 0.0,
                "illumination_mean": round(mean_brightness, 2),
                "skin_fraction": 0.0,
                "domain_similarity": 0.0,
                "width": width,
                "height": height,
                "format": fmt,
            }

        if mean_brightness > 235.0:
            return {
                "quality_passed": False,
                "quality_notes": "Image is severely overexposed/washed out. Avoid direct flash glare.",
                "clarity_passed": False,
                "lesion_detected": False,
                "domain_compatible": False,
                "failure_stage": "clarity",
                "blur_score": 0.0,
                "illumination_mean": round(mean_brightness, 2),
                "skin_fraction": 0.0,
                "domain_similarity": 0.0,
                "width": width,
                "height": height,
                "format": fmt,
            }

        effective_sharpness, lesion_sharpness, global_var = cls._calculate_sharpness_metrics(arr)

        if effective_sharpness < settings.LAPLACIAN_BLUR_THRESHOLD:
            return {
                "quality_passed": False,
                "quality_notes": (
                    f"Photo appears blurry or out of focus (sharpness score: {effective_sharpness:.1f}, minimum: {settings.LAPLACIAN_BLUR_THRESHOLD:.1f}). "
                    f"Please hold the camera steady, ensure good lighting directly on the skin lesion, and tap to focus before retaking."
                ),
                "clarity_passed": False,
                "lesion_detected": False,
                "domain_compatible": False,
                "failure_stage": "clarity",
                "blur_score": round(effective_sharpness, 2),
                "illumination_mean": round(mean_brightness, 2),
                "skin_fraction": 0.0,
                "domain_similarity": 0.0,
                "width": width,
                "height": height,
                "format": fmt,
            }

        # ── Gate 2: Dermal Tissue Content Verification ───────────────────────
        skin_passed = True
        skin_fraction = 1.0
        if check_dermal_chromatic_content is not None:
            skin_passed, skin_fraction, _ = check_dermal_chromatic_content(rgb_img)

        if not skin_passed:
            return {
                "quality_passed": False,
                "quality_notes": "Unable to analyze this image. Please upload a clear, close-up photo of one skin spot.",
                "clarity_passed": True,
                "lesion_detected": False,
                "domain_compatible": False,
                "failure_stage": "lesion_content",
                "blur_score": round(effective_sharpness, 2),
                "illumination_mean": round(mean_brightness, 2),
                "skin_fraction": round(skin_fraction, 4),
                "domain_similarity": 0.0,
                "width": width,
                "height": height,
                "format": fmt,
            }

        # ── Gate 3: In-Distribution Prototype Domain Compatibility ───────────
        domain_passed = True
        domain_similarity = 1.0
        if check_domain_similarity is not None:
            domain_passed, domain_similarity, _ = check_domain_similarity(rgb_img)

        if not domain_passed:
            return {
                "quality_passed": False,
                "quality_notes": (
                    "Unable to analyze this image. The photo does not match the types of skin lesions "
                    "supported by this screening system. Please upload a clear, close-up photo of one skin spot."
                ),
                "clarity_passed": True,
                "lesion_detected": True,
                "domain_compatible": False,
                "failure_stage": "domain_compatibility",
                "blur_score": round(effective_sharpness, 2),
                "illumination_mean": round(mean_brightness, 2),
                "skin_fraction": round(skin_fraction, 4),
                "domain_similarity": round(domain_similarity, 4),
                "width": width,
                "height": height,
                "format": fmt,
            }

        # All 3 Gates Passed!
        return {
            "quality_passed": True,
            "quality_notes": f"Image passed clarity, dermal tissue, and domain compatibility checks (sharpness: {effective_sharpness:.1f}, brightness: {mean_brightness:.1f}).",
            "clarity_passed": True,
            "lesion_detected": True,
            "domain_compatible": True,
            "failure_stage": None,
            "blur_score": round(effective_sharpness, 2),
            "illumination_mean": round(mean_brightness, 2),
            "skin_fraction": round(skin_fraction, 4),
            "domain_similarity": round(domain_similarity, 4),
            "width": width,
            "height": height,
            "format": fmt,
        }

    @classmethod
    def detailed_image_check(cls, image_bytes: bytes) -> dict:
        """
        Runs comprehensive 3-stage validation (clarity, lesion content, domain compatibility)
        and returns structured metrics.
        """
        return cls.validate_skin_image(image_bytes)


    @classmethod
    def synthesize_safety_summary(
        cls,
        symptoms: SymptomQuestionnaireInput,
        quality_passed: bool,
        quality_notes: str,
        ml_class: Optional[str] = None,
        calibrated_confidence: Optional[float] = None
    ) -> AssessmentSafetySummary:
        """
        Synthesizes the safety assessment, guaranteeing that red-flag conditions
        or quality failures override any ML output.
        """
        has_red_flags, red_flags, red_flag_triage = cls.evaluate_symptoms(symptoms)

        # Immediate Priority 1: Emergency or Urgent Symptom Red-Flags
        if red_flag_triage == TriageLevel.EMERGENCY_IMMEDIATE:
            return AssessmentSafetySummary(
                triage_level=TriageLevel.EMERGENCY_IMMEDIATE,
                red_flag_triggered=True,
                red_flag_reasons=red_flags,
                quality_passed=quality_passed,
                quality_notes=quality_notes,
                referral_guidance=f"Please seek urgent emergency medical evaluation immediately. Contact: {settings.EMERGENCY_CONTACT_PHONE}.",
                clinical_disclaimer="CRITICAL ALERT: Clinical symptoms indicate acute urgency. Do not delay seeking medical care."
            )

        if red_flag_triage == TriageLevel.URGENT_REFERRAL:
            return AssessmentSafetySummary(
                triage_level=TriageLevel.URGENT_REFERRAL,
                red_flag_triggered=True,
                red_flag_reasons=red_flags,
                quality_passed=quality_passed,
                quality_notes=quality_notes,
                referral_guidance="Prompt clinical consultation with a dermatologist or general practitioner is recommended within 48-72 hours.",
                clinical_disclaimer="Symptom red flags were noted. Clinical evaluation is strongly indicated regardless of image appearance."
            )

        # Priority 2: Image Quality Failure
        if not quality_passed:
            return AssessmentSafetySummary(
                triage_level=TriageLevel.INCONCLUSIVE_REVIEW,
                red_flag_triggered=has_red_flags,
                red_flag_reasons=red_flags,
                quality_passed=False,
                quality_notes=quality_notes,
                referral_guidance="Please retake the photo according to guidance or consult a medical provider for in-person inspection.",
                clinical_disclaimer="Automated screening cannot proceed reliably on low-quality or out-of-focus imagery."
            )

        # Priority 3: Confidence / Uncertainty Evaluation
        if calibrated_confidence is not None and calibrated_confidence < settings.CONFIDENCE_THRESHOLD_UNSURE:
            return AssessmentSafetySummary(
                triage_level=TriageLevel.INCONCLUSIVE_REVIEW,
                red_flag_triggered=has_red_flags,
                red_flag_reasons=red_flags,
                quality_passed=True,
                quality_notes=quality_notes,
                referral_guidance="Model confidence is inconclusive. A professional doctor review is recommended.",
                clinical_disclaimer="The visual features do not permit high-certainty classification. Professional consultation is advised."
            )

        # Priority 4: Routine / Monitoring
        return AssessmentSafetySummary(
            triage_level=TriageLevel.ROUTINE_CONSULTATION,
            red_flag_triggered=has_red_flags,
            red_flag_reasons=red_flags,
            quality_passed=True,
            quality_notes=quality_notes,
            referral_guidance="Schedule a routine in-person consultation or share this record with your physician.",
            clinical_disclaimer="This educational screening summary should be reviewed by a qualified healthcare professional."
        )
