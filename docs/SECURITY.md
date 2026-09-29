# Security, Privacy & Compliance Architecture

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Status:** Active Policy Specification  
> **Classification:** Internal Research Prototype Standard

---

## 1. Threat Model & Healthcare Context

Healthcare information systems handle sensitive data. Although this project is an academic research prototype, it is engineered to model defense-in-depth principles:

| Threat Vector | Potential Impact | Architectural Mitigation |
| :--- | :--- | :--- |
| **Unauthorized Record Access** | Patient privacy breach | Strict RBAC + Row-level ownership verification + Mandatory consent checks |
| **Malicious File Uploads** | Remote code execution / Server exploit | Strict MIME validation, random UUID file renaming, isolated storage directory |
| **Tampering with Audit Records** | Evading accountability | Immutable append-only audit log table with foreign keys |
| **Brute Force on Auth** | Account takeover | Cryptographic password hashing (Argon2/Bcrypt) + Rate limiting hooks |
| **AI Output Misinterpretation** | Patient mistaking AI for diagnosis | Mandatory standardized disclaimer headers, uncertain status badges, absence of prescribing features |

---

## 2. Authentication & Authorization

### 2.1. Password Security
- **Hashing Algorithm:** Bcrypt / Argon2 with salted iterations. Plaintext passwords are never logged, stored, or returned in API responses.
- **Complexity Rules:** Minimum 8 characters, containing uppercase, lowercase, numbers, and special characters.

### 2.2. Role-Based Access Control (RBAC)
The system establishes three strictly isolated roles:
1. `ROLE_PATIENT`:
   - Can create and view only their own profile, assessments, and medication records.
   - Must explicitly grant consent before any record is visible to a designated doctor.
2. `ROLE_DOCTOR`:
   - Can only view records of patients who have created an active referral to that doctor.
   - Can add clinical notes, confirm/override AI triages, and send structured follow-up advice.
   - Cannot view patients outside their authorized referral pool.
3. `ROLE_ADMIN`:
   - Manages user accounts, doctor verification statuses, and system audit logs.
   - Cannot view patient images or medical records directly without generating a logged privacy justification.

---

## 3. Data Privacy & Patient Consent

### 3.1. Consent Management
Data sharing follows an explicit consent model:
- `CONSENT_REFERRAL`: Granted per-doctor for clinical review. Can be revoked by the patient.
- `CONSENT_RESEARCH_DEIDENTIFIED`: Optional opt-in to allow anonymized image/symptom data for model retraining.

### 3.2. De-identification & Minimization
- Assessment images stored on disk are renamed to cryptographic UUIDs (e.g., `550e8400-e29b-41d4-a716-446655440000.jpg`). Original filenames (which may contain personal identifying metadata) are stripped immediately.
- EXIF metadata (GPS location coordinates, camera serial numbers, timestamps) is stripped upon upload.

### 3.3. Right to Erasure & Data Export
- Patients have the capability to request an export of their complete health timeline in structured JSON format.
- Deletion endpoints cascade through assessment images and records in compliance with data minimization standards.

---

## 4. Secure File Handling Architecture

File uploads represent a significant attack surface in medical screening applications:

1. **MIME & Magic Byte Verification:** Files are verified not only by client-supplied extension (`.jpg`, `.jpeg`, `.png`), but through binary magic-byte inspection (e.g., via `python-magic` or Pillow image verification).
2. **File Size Bounds:** Strict 15 MB cap enforced at the reverse-proxy/FastAPI gateway level.
3. **Storage Isolation:** Uploads are stored outside of the web server document root and served strictly through authenticated API proxy endpoints.

---

## 5. Audit Trail & Logging

To ensure traceability, all security-sensitive actions generate an immutable audit log:

```sql
CREATE TABLE audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_id VARCHAR(36) NOT NULL,
    action_type VARCHAR(64) NOT NULL, -- AUTH_LOGIN, RECORD_VIEW, REFERRAL_CONSENT, DOCTOR_OVERRIDE
    resource_id VARCHAR(36),
    ip_address VARCHAR(45),
    user_agent VARCHAR(255),
    details TEXT
);
```

Logs are configured to omit sensitive credentials, session tokens, or patient PII.
