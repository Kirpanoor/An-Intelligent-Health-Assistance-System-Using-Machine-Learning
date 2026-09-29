# AI Safety, Uncertainty & Referral Guardrails

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Component:** Safety & Referral Engine (`app.services.safety_engine`)  
> **Status:** Production Safety Specification

---

## 1. Safety Architecture Philosophy

In healthcare applications, machine learning classifiers must never operate as unconstrained decision-makers. The **Safety & Referral Engine** is engineered as an **autonomous, deterministic rule system** that wraps all ML outputs and enforces strict clinical guardrails.

```
       +---------------------------------------------+
       |   Patient Upload: Image + Questionnaire     |
       +----------------------+----------------------+
                              |
       +----------------------v----------------------+
       |   STAGE 1: Pre-Inference Red Flag Check     |
       |  (Severe pain, spontaneous bleeding, fever) |
       +----------------------+----------------------+
                              |
                   Is Red Flag Triggered?
                  /                      \
             [YES]                        [NO]
               |                            |
    +----------v----------+       +---------v---------+
    | IMMEDIATE URGENT    |       | STAGE 2: Image    |
    | TRIAGE OVERRIDE     |       | Quality Gate      |
    | (Emergency referral)|       +---------+---------+
    +---------------------+                 |
                                      Passed Quality?
                                     /               \
                                [YES]                 [NO]
                                  |                     |
                       +----------v---------+   +-------v-------+
                       | STAGE 3: Model     |   | REJECT UPLOAD |
                       | ML Inference       |   | Prompt Retake |
                       +----------+---------+   +---------------+
                                  |
                       +----------v---------+
                       | STAGE 4: Post-Hoc  |
                       | Uncertainty & Risk |
                       +----------+---------+
                                  |
                       +----------v---------+
                       | STAGE 5: Synthesis |
                       | Cautious Education |
                       +--------------------+
```

---

## 2. Deterministic Red-Flag Rules

The safety engine immediately flags cases for priority medical attention if any of the following clinical indicators are affirmed in the questionnaire:

1. **Active/Spontaneous Bleeding:** Lesion bleeds freely without trauma.
2. **Rapid Morphological Change:** Doubled in size or drastically altered shape in under 4 weeks.
3. **Severe Acute Pain:** Reported pain severity $\ge 8/10$ or throbbing nocturnal pain.
4. **Ulceration & Systemic Symptoms:** Open non-healing ulcer accompanied by chills or fever.

**Action:** The system issues a `TRIAGE_URGENT_REFERRAL` alert with local emergency and clinic contact numbers, superseding any ML prediction.

---

## 3. Uncertainty & Abstention Protocols

The model is programmatically forbidden from forcing a classification when conditions are ambiguous:

### 3.1. Image Quality Rejection Gate
- **Laplacian Blur Variance:** If $\sigma_{Laplacian}^2 < 80.0$, the image is deemed blurry.
- **Illumination Index:** Mean pixel intensity $< 35$ (too dark) or $> 230$ (overexposed/blown out).
- **Result:** Status `REJECTED_QUALITY_FAILURE`. The user is instructed:  
  *“The image is too blurry or poorly lit. Please retake the photo in well-distributed, natural daylight.”*

### 3.2. Calibrated Confidence Thresholding
- **High Confidence Boundary:** $p_{max} \ge 0.85 \implies$ Class noted with standard caution.
- **Moderate Confidence Boundary:** $0.60 \le p_{max} < 0.85 \implies$ Low-specificity educational category.
- **Abstention Zone:** $p_{max} < 0.60 \implies$ Assessment marked `INCONCLUSIVE`.  
  *“The system is uncertain regarding this image. Please consult a qualified doctor for a dermatological examination.”*

---

## 4. Prescribing & Diagnostic Restrictions

1. **No Autonomous Prescribing:**
   - Under no circumstances shall the web application or AI chat assistant suggest, prescribe, or adjust dosages of prescription drugs (e.g., corticosteroids, antibiotics, antifungals).
   - Any query regarding prescription medication triggers a standard safe deflection:  
     *“I am an AI assistant and cannot prescribe or modify medications. Please speak with your doctor or pharmacist.”*
2. **Definitive Language Prohibition:**
   - Forbidden terms: *"You have melanoma"*, *"This lesion is completely benign"*, *"No doctor visit needed"*.
   - Mandated terms: *"Image features exhibit patterns commonly associated with..."*, *"Clinical evaluation by a medical doctor is necessary for diagnosis"*.

---

## 5. Doctor Review & Clinical Oversight

Every assessment can be routed to an authorized medical doctor upon patient request:
- **Doctor Authority:** The doctor has the explicit ability to review the raw image, view the Grad-CAM model attention, read the patient's symptoms, and **confirm, modify, or override** the preliminary triage status.
- **Audit Logging:** All doctor modifications are timestamped and preserved in the audit log for clinical accountability.
