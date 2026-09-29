# Dataset Provenance, Ethics & Acquisition Guide

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Status:** Dataset Candidate Evaluation Document  
> **Rule:** No dataset shall be reported as ingested until physically downloaded, verified via checksum, and validated.

---

## 1. Candidate Dataset Investigation

Our platform prioritizes accessible, smartphone-based skin disease triage rather than requiring clinical dermatoscope attachments. The following public research datasets have been identified and analyzed for suitability:

### 1.1. Primary Candidate: PAD-UFES-20
- **Full Title:** Dermatological Dataset Collected by Smartphone (Federal University of Espírito Santo, Brazil)
- **Modality:** Clinical photographs acquired using various standard smartphones (Samsung Galaxy S4/S5, iPhone SE, etc.).
- **Diagnostic Confirmation:** Biopsy-proven diagnoses (gold standard histopathology).
- **Scale:** ~2,298 images from 1,372 patients with 6 distinct lesion types.
- **Classes:**
  1. Basal Cell Carcinoma (BCC)
  2. Squamous Cell Carcinoma (SCC)
  3. Actinic Keratosis (ACK)
  4. Seborrheic Keratosis (SEK)
  5. Melanoma (MEL)
  6. Nevus (NEV)
- **Clinical Metadata:** Includes age, gender, lesion location, bleeding, itch, growth, and biopsy status.
- **Licensing & Terms:** Creative Commons Attribution 4.0 International (CC BY 4.0).
- **Suitability for Project:** **High.** Directly aligns with our core objective of smartphone-accessible screening.

### 1.2. Secondary / Research Benchmark: HAM10000
- **Full Title:** "Human Against Machine with 10,000 training images" (Tschandl et al., Nature Scientific Data 2018)
- **Modality:** High-resolution dermatoscopic images (dermatoscope polarized light).
- **Scale:** 10,015 dermatoscopic images.
- **Licensing:** CC BY-NC 4.0 (Non-commercial educational/research use).
- **Suitability for Project:** **Secondary/Benchmarking.** Useful for verifying model architecture baselines against published literature, but does not represent ordinary smartphone camera capture conditions.

---

## 2. Ingestion & Storage Policy

To adhere strictly to academic integrity and data privacy:
1. **No Phantom Datasets:** Models must never be trained or reported on fictitious data.
2. **Directory Isolation:** Raw dataset downloads must reside strictly in `ml/data/raw/` (ignored by Git).
3. **Data Preprocessing Records:** Processed datasets (rescaled, patient-split metadata CSVs) must reside in `ml/data/processed/`.
4. **Data Verification:** Every dataset download must be verified against an official MD5/SHA256 checksum before pipeline ingestion.

---

## 3. Data Download Procedure (When Approved)

When ready to train the baseline model:
```powershell
# 1. Download official metadata and image archives from Mendeley Data (PAD-UFES-20)
# 2. Extract into ml/data/raw/pad_ufes_20/
# 3. Execute the ingestion script:
python ml/src/data_loader.py --dataset pad_ufes_20
```

---

## 4. Academic Citations

- **PAD-UFES-20 Reference:**
  > Pacheco, A. G., Lima, G. R., Salomão, A. S., Krohling, B., Biral, G. G., de Angelo, G. G., ... & Krohling, R. A. (2020). *PAD-UFES-20: A skin lesion dataset composed for smartphone images.* Data in Brief, 32, 106221.
- **HAM10000 Reference:**
  > Tschandl, P., Rosendahl, C., & Kittler, H. (2018). *The HAM10000 dataset, a large collection of multi-source dermatoscopic images of common pigmented skin lesions.* Scientific Data, 5(1), 1-9.
