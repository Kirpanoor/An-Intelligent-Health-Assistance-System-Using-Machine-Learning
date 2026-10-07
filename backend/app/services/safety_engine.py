import io
import numpy as np
from PIL import Image
from typing import Tuple, List, Optional
from app.config import settings
from app.schemas.assessment import (
    SymptomQuestionnaireInput,
    TriStateAnswer,
    TriageLevel,
    AssessmentSafetySummary,
)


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
    def check_image_quality(image_bytes: bytes) -> Tuple[bool, str, float]:
        """
        Physical domain image quality and relevance pre-check.
        Computes luminance and edge variance (blur detection) via Pillow and NumPy.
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

                # 2. Focus / Blur Detection (Variance of 2D Laplacian approximation)
                # Kernel: [[0, 1, 0], [1, -4, 1], [0, 1, 0]]
                laplacian = (
                    arr[:-2, 1:-1] +
                    arr[2:, 1:-1] +
                    arr[1:-1, :-2] +
                    arr[1:-1, 2:] -
                    4 * arr[1:-1, 1:-1]
                )
                variance = float(np.var(laplacian))

                if variance < settings.LAPLACIAN_BLUR_THRESHOLD:
                    return (
                        False, 
                        f"Image appears blurry or out-of-focus (sharpness score: {variance:.1f}). "
                        f"Please stabilize the camera and retake a sharp photo.", 
                        variance
                    )

                return True, "Image passed focus and illumination quality gates.", variance

        except Exception as e:
            return False, f"Image processing error: {str(e)}", 0.0

    @classmethod
    def detailed_image_check(cls, image_bytes: bytes) -> dict:
        """
        Runs comprehensive physical optical validation and returns structured metrics.
        """
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                fmt = img.format
                width, height = img.size

                if fmt not in ["JPEG", "PNG", "JPG"]:
                    return {
                        "quality_passed": False,
                        "quality_notes": f"Unsupported image format: {fmt}. Please provide JPEG or PNG.",
                        "blur_score": 0.0,
                        "illumination_mean": 0.0,
                        "width": width,
                        "height": height,
                        "format": fmt or "UNKNOWN"
                    }

                if width < 150 or height < 150:
                    return {
                        "quality_passed": False,
                        "quality_notes": f"Resolution too low ({width}x{height}px). Minimum 150x150 required.",
                        "blur_score": 0.0,
                        "illumination_mean": 0.0,
                        "width": width,
                        "height": height,
                        "format": fmt
                    }

                gray = img.convert("L")
                arr = np.array(gray, dtype=np.float32)
                mean_brightness = float(np.mean(arr))

                if mean_brightness < 30.0:
                    return {
                        "quality_passed": False,
                        "quality_notes": "Image is underexposed (too dark). Retake photo under adequate illumination.",
                        "blur_score": 0.0,
                        "illumination_mean": round(mean_brightness, 2),
                        "width": width,
                        "height": height,
                        "format": fmt
                    }

                if mean_brightness > 235.0:
                    return {
                        "quality_passed": False,
                        "quality_notes": "Image is severely overexposed/washed out. Avoid direct flash glare.",
                        "blur_score": 0.0,
                        "illumination_mean": round(mean_brightness, 2),
                        "width": width,
                        "height": height,
                        "format": fmt
                    }

                laplacian = (
                    arr[:-2, 1:-1] +
                    arr[2:, 1:-1] +
                    arr[1:-1, :-2] +
                    arr[1:-1, 2:] -
                    4 * arr[1:-1, 1:-1]
                )
                variance = float(np.var(laplacian))

                if variance < settings.LAPLACIAN_BLUR_THRESHOLD:
                    return {
                        "quality_passed": False,
                        "quality_notes": f"Image appears blurry or out-of-focus (sharpness score: {variance:.1f}). Please stabilize the camera and retake a sharp photo.",
                        "blur_score": round(variance, 2),
                        "illumination_mean": round(mean_brightness, 2),
                        "width": width,
                        "height": height,
                        "format": fmt
                    }

                return {
                    "quality_passed": True,
                    "quality_notes": f"Image passed focus and illumination quality gates (sharpness: {variance:.1f}, brightness: {mean_brightness:.1f}).",
                    "blur_score": round(variance, 2),
                    "illumination_mean": round(mean_brightness, 2),
                    "width": width,
                    "height": height,
                    "format": fmt
                }

        except Exception as e:
            return {
                "quality_passed": False,
                "quality_notes": f"Image processing error: {str(e)}",
                "blur_score": 0.0,
                "illumination_mean": 0.0,
                "width": 0,
                "height": 0,
                "format": "UNKNOWN"
            }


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
