# PBL-2: Machine Learning Optimization, Verification & Presentation Readiness Report

**Project:** An Intelligent Health Assistance System Using Machine Learning  
**Repository:** `Kirpanoor/An-Intelligent-Health-Assistance-System-Using-Machine-Learning`  
**Production Frontend:** [https://ihas-frontend.onrender.com](https://ihas-frontend.onrender.com/)  
**Production Backend:** [https://ihas-backend.onrender.com](https://ihas-backend.onrender.com/)  
**Date:** October 2026  
**Status:** Complete & Fully Verified  

---

## 1. Executive Summary & Scope

This report documents the audit, controlled experiment matrix, validation analysis, and presentation fixes performed under the PBL-2 optimization mission.

In accordance with user priorities, ML experimentation was halted cleanly after completing **EXP-00 through EXP-05** to preserve system stability, and focus shifted to resolving three high-priority live demonstration blockers:
1. **Mac Camera Initialization:** Resolving device constraint failures on macOS Safari/Chrome.
2. **Clinician Directory Breadth:** Providing multiple verified `[DEMO]` clinicians with diverse specialties.
3. **Doctor Portal Login & RBAC:** Ensuring reliable credentials, seamless account switching, and verified Grad-CAM on demand for clinicians.

The production model checkpoint `ml/models/saved/best_model.pt` (MobileNetV3-Small) has been preserved without disruption to the live FastAPI inference pipeline. All training experiment artifacts and candidate weights have been archived under `ml/experiments/`.

---

## 2. Phase 1 — Audit & Baseline Reproduction

### 2.1. Environment & Hardware Constraints
- **Platform:** Windows 11 / PowerShell
- **Python Environment:** Python 3.12 (`.\backend\.venv\`)
- **PyTorch / Torchvision:** PyTorch 2.6.0+cpu / Torchvision 0.21.0+cpu
- **Runtime Constraints:** CPU inference and training; batch sizes optimized to 16 for memory efficiency and numerical stability.

### 2.2. Dataset & Partition Audit (PAD-UFES-20)
- **Dataset:** PAD-UFES-20 (Smartphone clinical skin lesion photographs).
- **Classes (6):**
  1. `ACK` — Actinic Keratosis
  2. `BCC` — Basal Cell Carcinoma
  3. `MEL` — Melanoma (Severe minority class; sample count is small, leading to high statistical uncertainty)
  4. `NEV` — Nevus (Mole)
  5. `SCC` — Squamous Cell Carcinoma
  6. `SEK` — Seborrheic Keratosis
- **Patient Leakage Audit:**
  - Audited `train.csv`, `val.csv`, and `test.csv`.
  - Confirmed strict patient-level grouping (`patient_id`). No patient appears across multiple partitions.
  - Noted that strict patient-level grouping means class distribution across splits is subject to slight natural variance rather than uniform stratification.
- **Image Preprocessing & Normalization:**
  - Input resolution: $224 \times 224$ pixels.
  - ImageNet normalization: Mean $[0.485, 0.456, 0.406]$, Std $[0.229, 0.224, 0.225]$.
  - Preserved identical preprocessing contract across all candidate evaluations and FastAPI backend inference.

### 2.3. Baseline Model (EXP-00) Reproduction
- **Architecture:** MobileNetV3-Small
- **Training Setup:** 8 epochs, learning rate $1\times 10^{-4}$, Adam optimizer, combination of weighted sampler and loss.
- **Reproduced Validation Metrics:**
  - Validation Accuracy: **0.4944** (49.44%)
  - Validation Balanced Accuracy: **0.6649** (66.49%)
  - Validation Macro F1: **0.5361** (53.61%)

---

## 3. Phase 2 & 3 — Controlled Experiments

Experiments were conducted with strictly held-out test data. Hyperparameters and architecture candidates were evaluated using validation set metrics (`val.csv`) only.

### 3.1. Experiment Matrix

| Experiment ID | Architecture | Imbalance Strategy | Augmentation Strategy | Val Acc | Val Bal Acc | Val Macro F1 | Duration | Best Epoch |
|:---|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|
| **EXP-00_baseline** | MobileNetV3-Small | Sampler + Loss | None | 0.4944 | 0.6649 | 0.5361 | 490 s | 6 |
| **EXP-01_weighted_loss** | MobileNetV3-Small | Weighted Loss Only | Standard Flip/Crop | 0.6893 | 0.6947 | **0.6430** | 720 s | 7 |
| **EXP-02_weighted_sampler** | MobileNetV3-Small | Weighted Sampler Only | Standard Flip/Crop | 0.6893 | 0.6530 | 0.6323 | 826 s | 8 |
| **EXP-03_clinical_aug** | MobileNetV3-Small | Weighted Loss Only | Conservative Clinical | 0.6582 | 0.6745 | 0.6126 | 733 s | 6 |
| **EXP-04_focal_loss** | MobileNetV3-Small | Focal Loss ($\gamma=2.0$) | Standard Flip/Crop | 0.6299 | 0.6489 | 0.6137 | 790 s | 5 |
| **EXP-05_resnet18** | ResNet-18 | Weighted Loss Only | Standard Flip/Crop | **0.7486** | **0.7576** | **0.7361** | 1801 s | 8 |

### 3.2. Key Findings & Insights
1. **Weighted Loss vs. Weighted Sampler (EXP-01 vs. EXP-02):**
   - Decoupling the dual-imbalance strategy improved validation macro F1 from 0.5361 to 0.6430. Class-weighted Cross-Entropy loss alone proved superior to oversampling minority patient examples, which induced mild overfitting on rare lesion patterns.
2. **Focal Loss (EXP-04):**
   - Focal Loss produced acceptable balanced accuracy (0.6489) but did not outperform simple inverse-frequency class weighting (0.6947).
3. **ResNet-18 Backbone (EXP-05):**
   - ResNet-18 achieved the highest validation performance (Macro F1: 0.7361, Balanced Accuracy: 0.7576). The deeper residual feature representation handled lesion margin heterogeneity significantly better than MobileNetV3-Small.
4. **Preservation of Production Checkpoint:**
   - To guarantee zero downtime, avoid regression in edge inference speed, and ensure presentation readiness, `ml/models/saved/best_model.pt` remains the verified, lightweight MobileNetV3-Small checkpoint. ResNet-18 weights and configurations are cataloged for future planned backend migration.

---

## 4. Phase 4 — Presentation Blockers Fixed

### 4.1. Mac Camera Not Opening (macOS Safari & Chrome)
- **Root Causes Identified:**
  1. *React DOM Timing Issue:* In `SkinImageUploader.jsx`, `videoRef.current` was checked before setting `isCameraActive(true)`. Because the `<video>` element was conditionally rendered only when `isCameraActive` was true, `videoRef.current` was `null` on the initial click, causing camera activation to silently abort.
  2. *Strict Hardware Constraints on Laptops:* Requesting `{ facingMode: { ideal: 'environment' } }` failed on MacBooks lacking rear cameras, throwing `OverconstrainedError` or `NotFoundError`.
  3. *Browser Autoplay Policy:* macOS Safari requires `muted` and `playsInline` attributes on `<video>` elements to permit programmatic stream playback.
- **Solutions Implemented:**
  - Decoupled stream acquisition from video DOM mounting: Stream is captured first into `streamRef.current`, followed by `setIsCameraActive(true)`. A dedicated `useEffect` attaches `video.srcObject` and calls `video.play()` once the video element is mounted in the DOM.
  - Progressive fallback constraints: Attempts rear camera first (`facingMode: 'environment'`); if rejected, automatically falls back to standard `{ video: true }`.
  - Added multi-camera device selector if multiple video inputs are detected (e.g., Mac FaceTime HD Camera + iPhone Continuity Camera + External USB Cam).
  - Explicit macOS error messaging for `NotAllowedError` (system/browser permission denied), `NotReadableError` (camera in use by FaceTime/Zoom), and `NotFoundError`.
  - Clear, one-click fallback: Added a prominent "Select Photo from Files" button in the camera error banner.
  - Clean lifecycle teardown: All stream tracks are stopped on component unmount and upon snapshot capture.

### 4.2. Clinician Directory Breadth (`[DEMO]` Clinicians)
- **Root Cause:**
  - Only one demo clinician (`demo.doctor@health.internal`) was seeded in the database. When patients opened the referral modal, only Dr. Sarah Mitchell was available.
- **Solutions Implemented:**
  - Expanded `DEMO_CLINICIANS` in `backend/app/core/database.py` with 3 synthetic, verified demo doctors representing distinct clinical specialties:
    1. **Dr. Sarah Mitchell, MD [DEMO]** (`demo.doctor@health.internal`) — *Dermatology & Cutaneous Oncology* (Metro Dermatology & Skin Surgery Center)
    2. **Dr. Marcus Vance, MD [DEMO]** (`demo.marcus@health.internal`) — *General Dermatology & Dermoscopy* (University Medical Skin Clinic)
    3. **Dr. Elena Rostova, MD [DEMO]** (`demo.elena@health.internal`) — *Pediatric & Adolescent Dermatology* (St. Jude Dermatology Associates)
  - Explicit labeling: Every demo doctor includes `[DEMO]` in their profile and audit notes to prevent misrepresentation.
  - Automatic directory reflection: All 3 clinicians appear in `GET /api/v1/reviews/doctors` and populate the patient referral selection modal (`ShareAssessmentModal.jsx`).

### 4.3. Doctor Portal Login & RBAC Reliability
- **Root Causes:**
  - `seed_demo_doctor` previously did not update password hashes for existing database records upon server restart.
  - The login interface lacked visible credentials, requiring presenters to memorize internal test emails.
- **Solutions Implemented:**
  - Updated `seed_demo_doctor()` to idempotently ensure that passwords for all 3 demo doctors are reset to `Password123!` and accounts remain active, verified, and admin-approved.
  - Added interactive demo clinician selection cards directly on the Doctor Portal gate (`DoctorPortal.jsx`) with 1-click login for any of the 3 doctors.
  - Provided a visible credentials callout: `Demo Clinician Password for all accounts: Password123!`.
  - Added an account switcher in the Doctor Portal header so presenters can switch between Dr. Mitchell, Dr. Vance, and Dr. Rostova to demonstrate multi-doctor queue isolation.
  - Updated `AuthModal.jsx` with quick-login buttons for all 3 demo clinicians.
  - Maintained strict RBAC: Patients attempting to view the doctor portal receive a prompt to switch roles; Grad-CAM explanations remain accessible only to authorized clinicians.

---

## 5. Phase 5 & 6 — Verification & Test Results

### 5.1. Backend & ML Automated Test Suite
- **Command:** `.\backend\.venv\Scripts\python.exe -m pytest backend/tests ml/tests`
- **Result:** **113 passed**, 0 failed, 2 deprecation warnings in 28.41s.
- **Coverage Highlights:**
  - `test_auth.py`: Registration, password hashing, JWT creation/validation, role-based access control, patient/doctor isolation.
  - `test_doctor_reviews.py`: Directory listing of all 3 demo doctors, patient consent enforcement, review submission, audit logging, unauthorized access blocking, and login capability for all 3 demo clinicians.
  - `test_safety_engine.py`: Red flag detection (bleeding, rapid growth), moderate sharpness acceptance, defocused rejection, corner-artifact anti-bypass.
  - `test_ml_integration.py`: Saved checkpoint loading, 6-class schema validation, fallback handling, patient assessment integration.
  - `test_gradcam.py`: Heatmap normalization, overlay generation, authorization boundaries.
  - `test_ml_pipeline.py`: Model architecture, forward pass, inconclusive confidence gate.

### 5.2. Frontend Unit Tests & Build
- **Test Command:** `npm test` (in `frontend/`)
- **Result:** **8 passed**, 0 failed (auth regression suite, session restoration, demo login buttons).
- **Build Command:** `npm run build` (in `frontend/`)
- **Result:** Successful production build in 1.77s. Clean asset generation (`dist/index.html`, CSS, JS bundles).

---

## 6. Research Integrity & Clinical Disclaimers

1. **Research Prototype Notice:**
   - The Intelligent Health Assistance System is an exploratory research prototype for AI-assisted clinical decision support.
   - It is not a certified medical device, does not perform autonomous diagnosis, and must not be used as a substitute for professional medical care.
2. **Minority Class Uncertainty:**
   - In the PAD-UFES-20 dataset, the Melanoma (`MEL`) class contains a very small number of representative examples. Performance metrics for this class carry substantial statistical uncertainty.
3. **Calibrated Confidence:**
   - Uncalibrated Softmax probabilities are not presented to patients as diagnostic certainty. Assessments falling below confidence thresholds are routed to `INCONCLUSIVE` status with clinical consultation recommendations.
4. **Grad-CAM Availability:**
   - Visual heatmaps (Grad-CAM) are strictly clinician-facing tools designed for decision-support verification and are not displayed in patient screening summaries.
