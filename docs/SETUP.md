# Local Development & Setup Guide

> **Project:** Intelligent Health Assistance System Using Machine Learning  
> **Target OS:** Windows 10/11 (with cross-platform macOS/Linux support)

---

## 1. Prerequisites Check

Verify the installed runtimes on your machine before beginning:

```powershell
# Verify Python (Expected 3.10+)
python --version
# Or if using Anaconda:
& "C:\Users\hp\anaconda3\python.exe" --version

# Verify Node.js and npm (Expected Node 18+, npm 9+)
node --version
npm --version

# Verify Git
git --version
```

---

## 2. Repository Configuration

Clone or navigate to the repository directory:
```powershell
cd c:\Users\hp\Documents\IntelligentHealthAssistanceSystem
```

Create your local `.env` configuration file from the template:
```powershell
Copy-Item .env.example .env
```
*Note: Ensure `SECRET_KEY` in `.env` is customized for your local environment.*

---

## 3. Backend Setup (FastAPI + Python)

### 3.1. Setting up the Python Virtual Environment
We recommend creating a virtual environment specifically for this project to keep dependencies strictly isolated:

```powershell
# Navigate into backend directory
cd backend

# Create virtual environment
python -m venv .venv

# If PowerShell displays a script execution policy error:
# Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Activate virtual environment:
.venv\Scripts\Activate.ps1
```

### 3.2. Installing Backend Dependencies
```powershell
pip install --upgrade pip
pip install -r requirements.txt
```

### 3.3. Initializing Database & Running Migrations
The application is pre-configured to use SQLite (`health_system.db`) out-of-the-box for rapid local development:
```powershell
# Run backend test suite to verify setup
pytest
```

### 3.4. Starting the Backend Server
```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- API Base URL: `http://127.0.0.1:8000`
- Interactive API Documentation (Swagger UI): `http://127.0.0.1:8000/docs`
- Alternative API Documentation (ReDoc): `http://127.0.0.1:8000/redoc`

---

## 4. Frontend Setup (Vite + React)

In a separate terminal window:

```powershell
# Navigate to the frontend directory
cd c:\Users\hp\Documents\IntelligentHealthAssistanceSystem\frontend

# Install dependencies
npm install

# Start the Vite development server
npm run dev
```

- Web Client URL: `http://localhost:5173`

---

## 5. Machine Learning Pipeline Setup (Optional for Baseline)

When preparing to run model training experiments:
```powershell
cd c:\Users\hp\Documents\IntelligentHealthAssistanceSystem\ml
# Review docs/DATASETS.md before downloading any training images
```

---

## 6. Troubleshooting Common Issues

### Issue 1: PowerShell Script Execution Policy
*Symptom:* `cannot be loaded because running scripts is disabled on this system.`  
*Resolution:* Run the following in your PowerShell session:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### Issue 2: Python Command Not Found (Windows Apps Alias)
*Symptom:* "Python was not found; run without arguments to install from the Microsoft Store..."  
*Resolution:* Use the full Anaconda Python path or ensure your System PATH includes:
`C:\Users\<username>\anaconda3` and `C:\Users\<username>\anaconda3\Scripts`.

### Issue 3: Port 8000 or 5173 Already in Use
*Resolution:* Specify an alternative port:
```powershell
uvicorn app.main:app --reload --port 8001
npm run dev -- --port 5174
```
