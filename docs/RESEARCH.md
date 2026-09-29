# Academic Research Plan & IEEE Publication Strategy

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Target Venue:** IEEE Transactions / IEEE Access / IEEE EMBC (Biomedical Engineering)  
> **Academic Integrity Statement:** All experimental claims, dataset statistics, and performance metrics must reflect real, verifiable, reproducible runs. No data or performance numbers shall be fabricated.

---

## 1. Research Questions & Hypotheses

This project explores three core research questions at the intersection of accessible computer vision, clinical decision support, and AI safety:

- **RQ1 (Accessibility & Quality Gating):**  
  *How does the introduction of an automated pre-inference quality gate (Laplacian variance and illumination bounds) affect the diagnostic accuracy and false-reassurance rate of smartphone-acquired dermatological models on the PAD-UFES-20 dataset?*  
  - *Hypothesis:* Pre-filtering out-of-focus or poorly lit images will reduce high-entropy misclassifications by at least 15% compared to ungated inference.

- **RQ2 (Safety Decoupling vs. Monolithic Classifiers):**  
  *Does decoupling clinical red-flag rules from the statistical ML classifier significantly reduce high-risk false-negative referrals when evaluating malignant lesions presenting with acute symptoms?*  
  - *Hypothesis:* A dual-engine architecture guarantees 100% triage recall on urgent red-flag cases regardless of classification error or model bias.

- **RQ3 (Multimodal Synergy in Smartphone Triage):**  
  *Does combining deep visual representations from smartphone images with structured tabular symptom features (duration, itching, rapid growth, bleeding) outperform image-only backbones in balanced accuracy across imbalanced skin pathologies?*  
  - *Hypothesis:* Multimodal fusion will yield statistically significant improvements in Macro-F1 score, especially for morphologically similar classes (e.g., Actinic Keratosis vs. Squamous Cell Carcinoma).

---

## 2. Experimental Methodology & Rigor

### 2.1. Dataset Hygiene & Patient-Level Splitting
To avoid overestimating performance:
- Strict patient-level grouping (`GroupShuffleSplit` on `patient_id`) ensures images from the same patient never appear in both train and test splits.
- Experiments run over a minimum of 5 seeds to compute confidence intervals ($\mu \pm \sigma$).

### 2.2. Baseline & Proposed Models
1. **Baseline Model:** Pretrained ResNet-18 (Image-only).
2. **Proposed Model A:** Pretrained EfficientNet-B0 with temperature scaling calibration.
3. **Proposed Model B (Multimodal):** EfficientNet-B0 feature extractor fused with a 2-layer MLP processing standardized symptom embeddings.

### 2.3. Quantitative Metrics
- **Balanced Accuracy:** $\frac{1}{K}\sum_{i=1}^{K}\frac{TP_i}{P_i}$ (robust against heavy class imbalance)
- **Macro F1-Score & Per-Class Sensitivity (Recall)**
- **Expected Calibration Error (ECE):** Measuring calibration between confidence and true accuracy
- **Brier Score:** Measuring mean squared difference between predicted probabilities and one-hot outcomes

---

## 3. Explainability & Human-in-the-Loop Validation

- **Grad-CAM Visualization:** Generated for all test cases and evaluated for spatial concentration over true lesion boundaries.
- **Clinician Review Simulation:** Doctor interface allowing clinicians to inspect Grad-CAM activations alongside raw images, measuring clinician confidence and disagreement rates.

---

## 4. Planned IEEE Paper Structure

1. **Title:** *An Accessible, Uncertainty-Aware Dermatological Triage Framework Combining Smartphone Imagery, Multimodal Symptoms, and Deterministic Safety Decoupling*
2. **Abstract:** Problem statement, smartphone-accessibility motivation, dual-engine methodology, key empirical results, and clinical disclaimers.
3. **Introduction:** Global dermatology access gap, dermatoscope vs. smartphone challenges, need for explainable and uncertainty-aware triage.
4. **Related Work:** Deep learning in dermatology (ISIC, HAM10000), multimodal clinical AI, uncertainty quantification in medical imaging.
5. **System Architecture & Methodology:** Decoupled safety engine, image quality gating, CNN feature extraction, multimodal fusion, Grad-CAM generation.
6. **Experimental Setup:** PAD-UFES-20 dataset, patient-stratified partitioning, training hyper-parameters, calibration protocols.
7. **Results & Discussion:** Quantitative metric tables, confusion matrices, calibration curves, qualitative Grad-CAM case studies, error analysis.
8. **Limitations & Ethical Considerations:** Need for in-person biopsy, demographic representation, lighting sensitivity, non-prescriptive limits.
9. **Conclusion:** Summary of findings and roadmap for future clinical research.
