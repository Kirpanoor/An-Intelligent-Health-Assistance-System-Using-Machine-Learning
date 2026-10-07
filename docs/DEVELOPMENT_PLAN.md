# Development Roadmap & Milestone Tracker

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Timeline:** 4–5 Week Iterative Development Plan  
> **Methodology:** Incremental Agile (Inspect → Plan → Implement → Test → Run → Verify → Document)

---

## 1. Project Phase Breakdown

```
[Phase 1: Foundation & Skeletons] (CURRENT)
        │
        ▼
[Phase 2: Database Schema & Authentication (RBAC)]
        │
        ▼
[Phase 3: Assessment UI, Camera/Upload & Quality Gate]
        │
        ▼
[Phase 4: Dataset Ingestion & Baseline ML Pipeline]
        │
        ▼
[Phase 5: Safety Engine, Uncertainty, Explainability (Grad-CAM)]
        │
        ▼
[Phase 6: Doctor Review Portal & Clinical Overrides]
        │
        ▼
[Phase 7: Longitudinal Timeline, Medications & AI Assistant]
        │
        ▼
[Phase 8: Validation, Automated Testing & Research Paper Readiness]
```

---

## 2. Priority Matrix

### 🟢 P0 — MUST WORK (Core Foundation & Critical Path)
- [x] **Task 1.1:** Inspect workspace & machine environment (Python 3.13, Node 20, Git).
- [x] **Task 1.2:** Initialize Git repository (`main` branch) with `.gitignore` and `.env.example`.
- [x] **Task 1.3:** Author comprehensive architectural, security, ML, safety, and dataset documentation.
- [ ] **Task 1.4:** Build initial backend skeleton (FastAPI) with health check and modular folder hierarchy.
- [ ] **Task 1.5:** Build initial modern, responsive frontend skeleton (Vite + React) with rich aesthetics.
- [ ] **Task 1.6:** Verify end-to-end local startup and pass automated unit/smoke tests.
- [x] **Task 2.1:** Implement relational database models (User, Patient, Doctor, Assessment, AuditLog).
- [x] **Task 2.2:** Build JWT authentication, Argon2/Bcrypt password hashing, and RBAC middleware.
- [x] **Task 3.1:** Implement patient skin assessment UI with responsive camera/upload support and preview (1-3 images).
- [x] **Task 3.2:** Develop image quality gate (blur detection, illumination bounds, format validation, resolution checks).
- [x] **Task 3.3:** Build structured adaptive symptom questionnaire supporting explicit "Not Sure" states distinct from "No".
- [x] **Task 3.4:** Implement secure assessment creation, patient data isolation, history retrieval, and truthful AI status.
- [ ] **Task 4.1:** Establish reproducible dataset ingestion pipeline with patient-level splitting.
- [ ] **Task 4.2:** Train and evaluate verifiable baseline ML classification model.
- [ ] **Task 4.3:** Build inference service with confidence calibration (temperature scaling).
- [ ] **Task 5.1:** Implement deterministic Safety & Referral Engine (red-flag triggers, abstention logic).
- [ ] **Task 5.2:** Implement Grad-CAM explainability module labeled as model attention.
- [ ] **Task 6.1:** Build Doctor Portal with referral queue, assessment detail, and triage override capability.
- [ ] **Task 7.1:** Implement medication adherence tracker and longitudinal photo timeline.
- [ ] **Task 7.2:** Build AI Assistant architecture with pluggable provider abstraction and medical guardrails.

### 🟡 P1 — HIGH VALUE (Enhancements)
- [ ] Multimodal fusion (Image + tabular symptom embeddings).
- [ ] Secure patient-to-doctor messaging channel.
- [ ] PDF report generation for clinical reviews.
- [ ] Demo mode with rich synthetic patient profiles.

### 🔵 P2 — RESEARCH & ADVANCED MLOps
- [ ] Out-of-Distribution (OOD) detection module.
- [ ] Subgroup fairness and demographic sensitivity analysis.
- [ ] Research experiment dashboard in Admin portal.

---

## 3. Progress Log

| Date | Phase | Changes / Milestones Completed | Status |
| :--- | :--- | :--- | :--- |
| **2026-09-29** | Phase 1 | Environment discovery, git initialization, architecture docs, .env.example, .gitignore created | **Completed** |
| **2026-09-30** | Phase 2 | Relational schema, SQLite DB, Argon2/Bcrypt auth, JWT tokens, RBAC endpoints & 56 automated tests | **Completed** |
| **2026-09-30** | Phase 3 | Patient Dashboard, 1-3 image upload with optical quality check, symptom questionnaire, safety triage, history retrieval, data isolation & 71 tests passing | **Completed** |

