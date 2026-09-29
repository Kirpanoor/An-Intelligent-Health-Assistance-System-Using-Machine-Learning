# Intellectual Property & Engineering Innovation Log

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Status:** Academic Engineering Invention & Design Log  
> **Notice:** This document logs internal design innovations, technical differentiators, and engineering decisions. It is an academic design log and **does not** constitute a legal claim of patentability, patent issuance, or clinical certification.

---

## 1. Technical Differentiators & Potential Innovations

The system explores several original software and systems engineering contributions tailored for accessible healthcare:

### Innovation 1: Decoupled Dual-Engine Clinical Triage
- **Prior Art Limitation:** Conventional medical AI prototypes directly map model classification output to user diagnosis. If the model misclassifies a malignant lesion as benign, the user receives an unsafe false reassurance.
- **Our Technical Approach:** A decoupled dual-engine architecture where the **Deterministic Safety Engine** operates independently from the **Machine Learning Inference Engine**. Red-flag symptom checks (spontaneous bleeding, rapid size expansion, acute severe pain) take precedence over statistical classifications, guaranteeing emergency guidance regardless of classifier output.

### Innovation 2: Calibrated Uncertainty Abstention & Pre-Inference Quality Gating
- **Prior Art Limitation:** Deep neural networks output uncalibrated Softmax distributions that frequently assign $>90\%$ confidence to blurry, non-skin, or ambiguous images.
- **Our Technical Approach:** A sequential gate comprising:
  1. *Physical Domain Validation:* Variance of Laplacian blur detection and luminance boundary verification before the image enters neural network memory.
  2. *Temperature-Scaled Confidence Calibration:* Enforces an explicit abstention boundary ($\tau = 0.60$), shifting uncertain cases to an `INCONCLUSIVE_REVIEW_REQUIRED` state instead of forcing arbitrary classifications.

### Innovation 3: Longitudinal Image Comparison with Explainability Persistence
- **Prior Art Limitation:** Skin assessments are commonly treated as isolated, one-off events without historical context.
- **Our Technical Approach:** An integrated patient timeline storing aligned images, Grad-CAM attention masks, and medication adherence logs, allowing reviewing dermatologists to visually inspect changes over time.

---

## 2. Chronological Engineering Decisions Log

| Entry ID | Date | Engineering Decision / Innovation Description | Contributor | Rationale / Context |
| :--- | :--- | :--- | :--- | :--- |
| **IP-001** | 2026-09-29 | Decouple Safety & Referral Engine from ML Inference Pipeline | Engineering Agent & Team | Prevents false negative AI predictions from suppressing urgent medical referral needs. |
| **IP-002** | 2026-09-29 | Mandate Patient-Level Splitting for all Dermatological Ingestion | Engineering Agent & Team | Prevents data leakage between train/val/test splits caused by multi-lesion patients. |
| **IP-003** | 2026-09-29 | Enforce Explicit Abstention ("Not Sure" & "Inconclusive") States | Engineering Agent & Team | Prevents forced choice bias in questionnaire and high-entropy image classifications. |
