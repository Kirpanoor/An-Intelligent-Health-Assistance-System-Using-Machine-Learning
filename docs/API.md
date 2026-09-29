# REST API Specification

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **API Version:** v1.0.0  
> **Interactive Documentation:** `/docs` (Swagger UI), `/redoc` (ReDoc)

---

## 1. API Standards & Error Conventions

All endpoints adhere to standard REST semantics and return JSON bodies.

### Standard Success Envelope
```json
{
  "status": "success",
  "data": { ... },
  "message": "Optional user-friendly notification message"
}
```

### Standard Error Envelope
```json
{
  "status": "error",
  "error_code": "RESOURCE_NOT_FOUND",
  "detail": "Descriptive message sanitized for client display",
  "timestamp": "2026-09-29T10:00:00Z"
}
```

---

## 2. Core Endpoint Specifications

### 2.1. System & Health
- **`GET /api/v1/health`**
  - **Description:** Verifies server responsiveness, database connection, and loaded ML model version.
  - **Auth:** None (Public).
  - **Response 200:**
    ```json
    {
      "status": "healthy",
      "version": "1.0.0",
      "environment": "development",
      "database": "connected",
      "ml_model_version": "v0.1.0-baseline"
    }
    ```

### 2.2. Authentication (`/api/v1/auth`)
- **`POST /api/v1/auth/register`**
  - **Body:** `{ "email": "user@example.com", "password": "...", "role": "PATIENT|DOCTOR|ADMIN", "full_name": "..." }`
- **`POST /api/v1/auth/login`**
  - **Body:** OAuth2 standard `application/x-www-form-urlencoded` (`username`, `password`).
  - **Response 200:** `{ "access_token": "jwt_token...", "token_type": "bearer", "role": "PATIENT" }`
- **`GET /api/v1/auth/me`**
  - **Auth:** Bearer Token. Returns authenticated profile and permissions.

### 2.3. Skin Assessments (`/api/v1/assessments`)
- **`POST /api/v1/assessments`**
  - **Auth:** Bearer Token (`ROLE_PATIENT`).
  - **Payload:** `multipart/form-data`:
    - `image`: Binary file (`image/jpeg`, `image/png`).
    - `symptoms`: JSON string `{ "duration_weeks": 3, "itch": true, "pain_score": 2, "bleeding": false, "rapid_growth": false }`
  - **Response 201:**
    ```json
    {
      "assessment_id": "c8b417e9-...",
      "timestamp": "2026-09-29T10:15:00Z",
      "triage_level": "ROUTINE_CONSULTATION",
      "safety_status": "PASSED_QUALITY_GATE",
      "model_indication": "Patterns consistent with Benign Keratotic Lesion",
      "calibrated_confidence": 0.88,
      "uncertainty_flag": false,
      "disclaimer": "This is an educational triage estimation and not a definitive medical diagnosis. Consult a doctor.",
      "has_explainability": true
    }
    ```
- **`GET /api/v1/assessments`**
  - **Description:** Returns paginated list of historical assessments for authenticated patient.
- **`GET /api/v1/assessments/{id}`**
  - **Description:** Returns detailed assessment with symptoms, images, and Grad-CAM attention map URL.

### 2.4. Doctor Review & Clinical Oversight (`/api/v1/doctor`)
- **`GET /api/v1/doctor/referrals`**
  - **Auth:** Bearer Token (`ROLE_DOCTOR`).
  - **Description:** List patient assessments shared with this doctor with active consent.
- **`POST /api/v1/doctor/reviews/{assessment_id}`**
  - **Auth:** Bearer Token (`ROLE_DOCTOR`).
  - **Body:** `{ "clinical_notes": "...", "override_triage": "URGENT", "recommended_action": "In-person biopsy recommended" }`

### 2.5. Medication Adherence (`/api/v1/medications`)
- **`GET /api/v1/medications`**
  - **Description:** Retrieve current patient medication schedule.
- **`POST /api/v1/medications`**
  - **Body:** `{ "name": "Cetirizine", "dosage": "10mg", "frequency": "Once daily", "instructions": "At bedtime" }`
- **`POST /api/v1/medications/{id}/log`**
  - **Body:** `{ "status": "TAKEN|SKIPPED", "timestamp": "...", "note": "Taken after dinner" }`

### 2.6. Admin & Audit Logs (`/api/v1/admin`)
- **`GET /api/v1/admin/audit-logs`**
  - **Auth:** Bearer Token (`ROLE_ADMIN`).
  - **Description:** Filterable query endpoint for system security events and triage logs.
