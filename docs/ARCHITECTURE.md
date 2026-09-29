# System Architecture Document

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Status:** Draft / Initial Architecture Specification  
> **Version:** 1.0.0

---

## 1. Architectural Philosophy & Design Principles

The Intelligent Health Assistance System is designed around four primary architectural principles:

1. **Strict Separation of Concerns:**
   - Statistical ML predictions are separated from clinical safety rules. The ML model outputs likelihood distributions and feature embeddings; the **Safety & Referral Engine** evaluates clinical rules, red-flags, and uncertainty boundaries independently.
2. **Accessible-First Engineering:**
   - Unlike existing systems that presuppose high-resolution dermatoscope attachments, this system is designed for standard camera sensors available on modern mobile devices. Pre-processing includes explicit quality and relevance gates.
3. **Defense in Depth for Medical Safety:**
   - The user interface, API layer, and database constraints independently enforce that no autonomous prescriptions or definitive diagnostic assertions are made.
4. **Provider-Agnostic Extensibility:**
   - External services (such as large language model backends, SMS notification gateways, and external hospital FHIR/EHR systems) are accessed through strict abstract interfaces (`Adapter` / `Strategy` patterns).

---

## 2. High-Level Subsystem Overview

```mermaid
graph TD
    Client["Responsive Web Application\n(Vite + React + Vanilla CSS)"] -->|HTTPS / JSON REST| Gateway["FastAPI Application Server"]

    subgraph "Backend Core Services"
        Gateway --> Auth["Authentication & RBAC\n(JWT, Argon2/Bcrypt)"]
        Gateway --> Router["API v1 Routers\n(Patients, Doctors, Admin)"]
        Router --> Audit["Audit Trail Logger"]
        Router --> SafetyEngine["Deterministic Safety\n& Referral Engine"]
        Router --> MLService["ML Inference Subsystem"]
        Router --> LLMService["Conversational AI Engine\n(Provider Abstraction)"]
    end

    subgraph "Persistence & Storage"
        Audit --> DB[("Relational Database\nSQLAlchemy (SQLite / PostgreSQL)")]
        Router --> DB
        Router --> FileStore["Secure File Storage\n(Encrypted Uploads)"]
    end

    subgraph "Machine Learning Engine"
        MLService --> QualityGate["Image Quality & Relevance Gate"]
        QualityGate --> FeatureExtractor["Pretrained CNN Backbone\n(EfficientNet / MobileNet)"]
        FeatureExtractor --> Classifier["Multi-class / Multimodal Head"]
        Classifier --> Uncertainty["Uncertainty & Calibration Estimator"]
        FeatureExtractor --> GradCAM["Grad-CAM Explainability Module"]
    end
```

---

## 3. Subsystem Breakdown

### 3.1. Frontend Web Client (`/frontend`)
- **Technology:** Vite, React (Functional Components + Hooks), Vanilla CSS Design System.
- **Responsibilities:**
  - Multi-role responsive UI (Patient, Doctor, Administrator).
  - Client-side camera capture via HTML5 MediaDevices API and fallback drag-and-drop file upload.
  - Client-side image preview and preliminary canvas-based aspect/size validation.
  - Adaptive multi-step symptom questionnaire with explicit support for "Not Sure" states.
  - Interactive visualization of Grad-CAM attention maps with clear disclaimer badges.
  - Medication adherence calendars and longitudinal comparison views.

### 3.2. Backend Application Gateway (`/backend/app`)
- **Technology:** Python 3.10+, FastAPI, Pydantic v2, Uvicorn.
- **Responsibilities:**
  - RESTful API routing with automatic OpenAPI / Swagger documentation.
  - Token-based authentication (OAuth2 Password Bearer with JWT).
  - Granular Role-Based Access Control (`PATIENT`, `DOCTOR`, `ADMIN`).
  - Request validation and sanitized error responses (no stack trace leakage).
  - Secure image upload handling with MIME validation, virus/malware inspection boundary, and directory segregation.

### 3.3. Deterministic Safety & Referral Engine (`/backend/app/services/safety_engine.py`)
- **Role:** Hard safety guardrail that operates **before and alongside** the ML inference results.
- **Key Invariants:**
  - **Red-Flag Interception:** Rapid bleeding, severe acute pain, systemic symptoms (e.g., high fever + rapidly expanding lesion) immediately trigger an `URGENT_REFERRAL` alert, overriding probabilistic ML outputs.
  - **Uncertainty & Abstention Gate:** If model confidence is below defined thresholds (e.g., $\tau_{low} < 0.60$) or entropy is high, the result is marked as `INCONCLUSIVE_REVIEW_REQUIRED`.
  - **Relevance Gate:** Non-skin images (or heavily blurred images) are rejected with clear instructional feedback requesting a retake under proper lighting.

### 3.4. Machine Learning & Explainability Engine (`/backend/app/ml` & `/ml`)
- **Pipeline Segments:**
  1. **Image Preprocessing:** Normalization, resizing to standard backbone resolutions (e.g., $224 \times 224$ or $256 \times 256$), data augmentation.
  2. **Model Architectures:** EfficientNet-B0/B2, MobileNetV3 (lightweight, edge-capable) pretrained on ImageNet and fine-tuned on clinical datasets (PAD-UFES-20).
  3. **Multimodal Fusion Layer (Phase 1):** Concatenation of image deep feature vectors with normalized tabular symptom embeddings.
  4. **Explainability Module:** Grad-CAM generation producing saliency heatmaps overlaid on the original image to display model attention regions.

### 3.5. Relational Database Layer (`/backend/app/models`)
- **Technology:** SQLAlchemy ORM, Alembic migrations.
- **Target Databases:** SQLite (for rapid zero-config local testing and development), PostgreSQL (for staging/production).
- **Core Entities:**
  - `User`: Base authentication credentials, email, password hash, role, active status.
  - `PatientProfile`: Demographics, medical history, known allergies, chronic conditions.
  - `DoctorProfile`: License number, specialization, verification status, clinic affiliation.
  - `SkinAssessment`: Top-level assessment session record linking patient, metadata, and timestamps.
  - `AssessmentImage`: Uploaded image paths, blur/quality score, resolution, MD5 hash.
  - `SymptomResponse`: Structured answers to the adaptive questionnaire (duration, pain score, itch, change).
  - `ModelPrediction`: Primary class, confidence score, raw logit distributions, model version string.
  - `ExplainabilityResult`: Path to generated Grad-CAM heatmap, attention region metadata.
  - `SafetyEvaluation`: Output from the deterministic safety engine, red-flag triggers, triage level.
  - `DoctorReview`: Clinical notes, override flag, confirmed diagnosis/recommendation, review timestamp.
  - `Medication`: Patient prescribed medications, dosage, schedule frequency.
  - `MedicationLog`: Daily adherence tracking (taken, skipped, timestamp).
  - `AuditLog`: Immutable action log for compliance, tracking user actions and data access.

---

## 4. Key Data Flows

### Assessment Creation & Evaluation Workflow
```mermaid
sequenceDiagram
    autonumber
    actor Patient
    participant Frontend as Web Client
    participant API as FastAPI Backend
    participant Safety as Safety Engine
    participant ML as ML Inference
    participant DB as Relational DB

    Patient->>Frontend: Upload image(s) + Answer symptoms
    Frontend->>API: POST /api/v1/assessments (Multipart: images + JSON questionnaire)
    API->>API: Validate JWT & User Role (PATIENT)
    API->>DB: Store initial Assessment record
    API->>Safety: Evaluate symptom questionnaire for Red Flags
    alt Red Flag Detected (e.g. Acute severe pain + bleeding)
        Safety-->>API: Return URGENT_CARE triage
        API->>DB: Record Safety Alert
        API-->>Frontend: Display Immediate Emergency Referral Guidance
    else No Urgent Red Flag
        API->>ML: Run Quality Pre-check & Model Inference
        ML->>ML: Image Quality & Relevance Check
        alt Image Fails Quality Gate
            ML-->>API: Reject: Blurred / Low Resolution
            API-->>Frontend: Prompt user for clear retake with guidance
        else Image Passed
            ML->>ML: Feature extraction + Softmax classification
            ML->>ML: Calculate uncertainty & Grad-CAM map
            ML-->>API: Return Prediction + Confidence + Heatmap
            API->>Safety: Correlate Model Output with Clinical Rules
            Safety-->>API: Synthesized Triage Status (Low / Moderate / Needs Review)
            API->>DB: Persist Predictions, Heatmap & Safety Status
            API-->>Frontend: Return Cautious Educational Summary & Next Steps
        end
    end
```

---

## 5. Security & Privacy by Design

- **Zero Secret Ingestion:** Secrets are sourced strictly from environment variables via Pydantic Settings.
- **Least Privilege Access:** Patients can only read their own assessments; Doctors can only view records explicitly referred to them with active patient consent.
- **Audit Traceability:** Every sensitive access event, referral sharing, and doctor annotation produces an append-only `AuditLog` row.
- **Sanitized Clinical Language:** The system enforces standard cautious phrasing templates on all patient-facing result views.
