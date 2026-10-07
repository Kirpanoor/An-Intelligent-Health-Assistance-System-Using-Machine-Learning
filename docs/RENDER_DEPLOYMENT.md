# Render Cloud Deployment Guide

This guide provides step-by-step instructions for deploying the **Intelligent Health Assistance System (IHAS)** to [Render](https://render.com).

The deployment architecture consists of:
1. **Managed PostgreSQL Database** (free tier / standard)
2. **Backend Web Service** (FastAPI Python service running PyTorch inference and safety engine)
3. **Frontend Static Site** (React / Vite single-page application)

---

## Method 1: Automatic Deployment via Render Blueprint (Recommended)

Render can automatically provision the database, backend web service, and frontend static site together using the included [`render.yaml`](../render.yaml) blueprint.

1. Push your repository to GitHub / GitLab.
2. Log in to [Render Dashboard](https://dashboard.render.com).
3. Click **New +** → **Blueprint**.
4. Connect your repository (`IntelligentHealthAssistanceSystem`).
5. Render will detect `render.yaml` and display the three resources:
   - `ihas-database` (PostgreSQL)
   - `ihas-backend` (Web Service)
   - `ihas-frontend` (Static Site)
6. Click **Apply**.
7. Once deployed, note your frontend URL (e.g. `https://ihas-frontend.onrender.com`) and ensure `FRONTEND_ORIGIN` on the backend matches it.

---

## Method 2: Manual Dashboard Setup

If you prefer to configure each service manually in the Render UI:

### Step 1: Create the PostgreSQL Database
1. Go to **New +** → **PostgreSQL**.
2. **Name**: `ihas-database`
3. **Database Name**: `health_system`
4. **User**: `ihas_user`
5. **Region**: Choose closest (e.g., Oregon / Frankfurt).
6. **Plan**: Free (or Starter).
7. Click **Create Database**.
8. Copy the **Internal Database URL** (e.g. `postgres://ihas_user:password@dpg-...-a/health_system`).

---

### Step 2: Create the Backend Web Service
1. Go to **New +** → **Web Service**.
2. Connect your Git repository.
3. Configure the service:
   - **Name**: `ihas-backend`
   - **Environment**: `Python`
   - **Region**: Same as database
   - **Branch**: `main`
   - **Root Directory**: *(leave blank for repository root)*
   - **Build Command**:
     ```bash
     pip install --upgrade pip && pip install -r backend/requirements.txt
     ```
   - **Start Command**:
     ```bash
     cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT
     ```
   - **Health Check Path**: `/api/v1/health`
4. **Environment Variables**:
   | Variable | Value / Description |
   |---|---|
   | `ENVIRONMENT` | `production` |
   | `DEBUG` | `False` |
   | `DATABASE_URL` | *Paste your PostgreSQL Internal Database URL from Step 1* |
   | `SECRET_KEY` | *Generate 64-char random hex key (`python -c "import secrets; print(secrets.token_hex(32))"`)* |
   | `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
   | `FRONTEND_ORIGIN` | `https://<your-frontend-app>.onrender.com` |
   | `CORS_ORIGINS` | `https://<your-frontend-app>.onrender.com` |
   | `ML_MODEL_VERSION` | `v1.0.0-mobilenetv3s` |
   | `CONFIDENCE_THRESHOLD_UNSURE` | `0.60` |
   | `CONFIDENCE_THRESHOLD_HIGH` | `0.85` |
5. Click **Create Web Service**.
6. Copy your backend service URL (e.g. `https://ihas-backend.onrender.com`).

---

### Step 3: Create the Frontend Static Site
1. Go to **New +** → **Static Site**.
2. Connect the same Git repository.
3. Configure the site:
   - **Name**: `ihas-frontend`
   - **Branch**: `main`
   - **Root Directory**: `frontend`
   - **Build Command**:
     ```bash
     npm install && npm run build
     ```
   - **Publish Directory**: `dist` (or `frontend/dist` if root directory is unset)
4. **Environment Variables**:
   | Variable | Value |
   |---|---|
   | `VITE_API_BASE_URL` | `https://ihas-backend.onrender.com` *(no trailing slash)* |
5. **Redirects / Rewrites** (for single-page routing):
   - **Type**: `Rewrite`
   - **Source**: `/*`
   - **Destination**: `/index.html`
6. Click **Create Static Site**.

---

## Pre-Deployment Verification Checklist

- [x] `.gitignore` tracks `ml/models/saved/best_model.pt` and saved model metadata.
- [x] `.gitignore` keeps `.env`, `health_system.db`, and raw datasets `ml/data/raw/*` uncommitted.
- [x] PostgreSQL driver `psycopg2-binary` is declared in `backend/requirements.txt`.
- [x] Backend database normalization handles `postgres://` and `postgresql://` URIs seamlessly.
- [x] All SQLAlchemy models and database queries use PostgreSQL-compatible types.
- [x] Backend CORS origin is configurable via `FRONTEND_ORIGIN` and `CORS_ORIGINS`.
- [x] Frontend API calls use environment-variable-backed `apiUrl()` helper (`VITE_API_BASE_URL`).
- [x] Production build passes cleanly with `npm run build`.
- [x] Complete backend and frontend test suites pass.
