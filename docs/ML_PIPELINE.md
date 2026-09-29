# Machine Learning Pipeline & Model Lifecycle

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Component:** ML & Computer Vision Subsystem  
> **Status:** Architecture & Research Specification

---

## 1. Pipeline Overview

The Machine Learning subsystem provides reproducible, audit-traceable, and calibrated screening predictions. Rather than acting as an isolated script, it is structured as an end-to-end reproducible pipeline:

```
[Raw Dataset Ingestion]
        │
        ▼
[Metadata Validation & Patient-Level Split] ────> [Train / Val / Test Sets]
        │
        ▼
[Data Preprocessing & Augmentation]
        │
        ▼
[Model Training & Transfer Learning]
        │
        ▼
[Calibration & Uncertainty Estimation]
        │
        ▼
[Explainability Generation (Grad-CAM)]
        │
        ▼
[Model Evaluation & Performance Artifacts] ────> [Confusion Matrix, Metrics JSON]
        │
        ▼
[Model Registry & FastAPI Inference Engine]
```

---

## 2. Ingestion & Splitting Strategy (Data Leakage Prevention)

### 2.1. Patient-Level Splitting (MANDATORY)
In clinical dermatology datasets (e.g., PAD-UFES-20), multiple images frequently originate from the same patient. Random sample splitting causes severe data leakage, resulting in inflated performance metrics and poor real-world generalization.

- **Split Rule:** The pipeline enforces `GroupKFold` or `GroupShuffleSplit` on the `patient_id` column.
- **Split Ratio:**
  - Training Set: 70% of unique patients
  - Validation Set: 15% of unique patients
  - Independent Test Set: 15% of unique patients

### 2.2. Class Imbalance Mitigation
Skin disease distributions in natural populations and datasets are heavily imbalanced.
- **Techniques Supported:**
  1. Class-weighted Cross-Entropy Loss: $w_c = \frac{N}{K \cdot N_c}$
  2. Balanced Batch Sampler during training epochs.
  3. Stratified patient grouping across rare lesion classes where possible.

---

## 3. Preprocessing & Data Augmentation

```python
# Standardized Transformation Specifications
# Resolution: 224x224 (Standard ImageNet backbone resolution)
# Normalization: ImageNet Mean & Std ([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])

Training Augmentations:
- Random Horizontal & Vertical Flips (p=0.5)
- Random Rotation (±20 degrees)
- Color Jitter (Brightness=0.1, Contrast=0.1)
- Subtle Affine Transforms

Validation/Inference Transformations:
- Center Crop / Aspect-ratio preserving Resize
- Normalization (NO random perturbations)
```

---

## 4. Model Architectures & Transfer Learning

1. **Phase 1 Baseline:**
   - Pretrained ResNet-18 or MobileNetV3-Small.
   - Purpose: Establish a verifiable, reproducible benchmark before deploying complex architectures.
2. **Phase 2 Production Classifier:**
   - EfficientNet-B0 / EfficientNet-B2 pretrained on ImageNet.
   - Fine-tuning strategy: Freeze feature extractor for initial warmup epochs, followed by end-to-end unfreezing with differential learning rates.
3. **Phase 3 Multimodal Fusion (Planned):**
   - Intermediate fusion concatenating the penultimate CNN feature embedding ($D = 512$ or $1280$) with a multi-layer perceptron (MLP) symptom embedding vector.

---

## 5. Post-Processing: Calibration & Uncertainty

Standard deep neural network classifiers with raw Softmax outputs tend to be overconfident even on out-of-distribution or ambiguous inputs.

- **Temperature Scaling:** Post-training validation optimization of a single temperature parameter $T > 0$ to minimize Negative Log Likelihood (NLL) and calibrate probability estimates:
  $$\hat{p}_i = \frac{\exp(z_i / T)}{\sum_j \exp(z_j / T)}$$
- **Uncertainty Rule:** If maximum calibrated confidence $\max(\hat{p}) < \tau_{threshold}$ (default: $0.60$), or prediction entropy exceeds the cutoff, the assessment outputs:
  `STATUS: INCONCLUSIVE (Low Model Confidence - Medical Consultation Recommended)`

---

## 6. Model Explainability (Grad-CAM)

To provide transparency to reviewing clinicians, the pipeline integrates Gradient-weighted Class Activation Mapping (Grad-CAM):
- Computes gradients of the target class score with respect to feature activation maps of the final convolutional layer.
- Generates a 2D heatmap highlighting pixels that positively influenced the prediction.
- **Labeling Standard:** All generated visualizations must be labeled:  
  *“Visualized Region of Model Attention — Not Definitive Pathology”*

---

## 7. Metrics & Reproducibility Standards

No model shall be deployed without an automated evaluation report recording:
- **Macro-averaged Precision, Recall, and F1-Score**
- **Balanced Accuracy** (to account for class imbalance)
- **Per-Class Sensitivity & Specificity**
- **Confusion Matrix Plot** saved as an SVG/PNG artifact
- **Dataset Version Hash & Random Seed** (default seed: `42`)
