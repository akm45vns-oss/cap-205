# Adaptive Learning System

**An AI-Driven Platform for Personalised Learning through Knowledge Tracing and Learner Analytics**

---

## Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (ES Modules), Fetch API, locally bundled Chart.js (v4.4.6) & Lucide Icons (v0.460.0) — **100% offline-ready**
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic, PyJWT, bcrypt, Uvicorn
- **Database:** SQLite (`adaptive_learning.db`, auto-created on startup; no external database server required)
- **Machine Learning:** Scikit-learn (Random Forest & Logistic Regression on OULAD Day-60 data), NumPy, Pandas, Joblib, Matplotlib, Bayesian Knowledge Tracing (BKT)
- **Testing:** Pytest (`backend/tests`), FastAPI TestClient

---

## One-Click Windows Startup (Recommended for Demonstration)

No PostgreSQL, Docker, or Node.js installation is required at runtime.

1. **First-time setup on a new Windows computer:**
   Double-click `setup.bat` in the project root (`cap205/`). It creates `.venv`, installs `backend/requirements.txt`, copies `.env.example` to `.env` if absent, and seeds `adaptive_learning.db`.
2. **Start the application:**
   Double-click `start.bat` (or run `start.bat` from Command Prompt). It verifies `.venv` and required packages, starts Uvicorn on `http://127.0.0.1:8000`, and opens your browser automatically.

---

## Manual Setup & Commands (PowerShell)

```powershell
# 1. Create virtual environment & install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r backend\requirements.txt

# 2. Optional environment configuration
Copy-Item .env.example .env

# 3. Seed demo accounts and local sample courses. Production skips courses and enrollments.
$env:PYTHONPATH="backend"
.\.venv\Scripts\python.exe -m app.seed

# 4. Run the server
$env:PYTHONPATH="backend"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### Access URLs
- **Landing Page:** http://127.0.0.1:8000/
- **About & Model Summary:** http://127.0.0.1:8000/about.html
- **Login / Register:** http://127.0.0.1:8000/login.html | http://127.0.0.1:8000/register.html
- **Health Endpoint:** http://127.0.0.1:8000/api/health
- **Swagger API Docs:** http://127.0.0.1:8000/docs

### Demonstration Accounts
- **Student:** `student@als.test` / `Student@123`
- **Teacher:** `teacher@als.test` / `Teacher@123`
- **Admin:** `admin@als.test` / `Admin@123`

*(Optional)* To generate a separate clean demonstration database (`demo_adaptive_learning.db`) with simulated learners populated strictly via the real quiz engine API while leaving `adaptive_learning.db` untouched:
```powershell
$env:PYTHONPATH="backend"
.\.venv\Scripts\python.exe ml\scripts\create_demo_db.py
```

---

## Automated Tests

```powershell
$env:PYTHONPATH="backend"
.\.venv\Scripts\pytest.exe -c backend\pytest.ini backend\tests -v
```

---

## Reproducing ML Training & Offline Evaluation

The repository includes the trained Day-60 Random Forest at `ml/artifacts/oulad_risk_model.joblib`. Docker copies this file and the saved results into the image. Inference requires no dataset download or training. When replacing the model, use a trusted training run, match the scikit-learn and Joblib versions in `backend/requirements.txt`, and verify the reference prediction in the backend tests.

Raw datasets are excluded from version control/portable inference backups due to file size. To re-run training or BKT evaluation:
- **OULAD At-Risk Model:**
  ```powershell
  .\.venv\Scripts\python.exe ml\scripts\download_oulad.py
  $env:PYTHONPATH="backend"; .\.venv\Scripts\python.exe ml\scripts\train_oulad.py
  ```
- **ASSISTments BKT Evaluation:** Place `assistments_2009_2010.csv` under `ml/data/` and run:
  ```powershell
  $env:PYTHONPATH="backend"; .\.venv\Scripts\python.exe ml\scripts\evaluate_bkt.py
  ```

---

## Portable Backup Contents

When archiving or transferring the application to another Windows computer, include:
- **Include:** `frontend/` (including `assets/vendor/`), `backend/`, `ml/artifacts/oulad_risk_model.joblib`, `ml/results/`, `ml/scripts/`, `docs/`, `setup.bat`, `start.bat`, `.env.example`, `.gitignore`, `README.md`, and project markdown documentation.
- **Exclude:** `.venv/`, `__pycache__/`, `.pytest_cache/`, `.env` (secrets), `*.db` / `*.db.bak*` (regenerated cleanly via `app.seed`), `*.log`, and large raw CSV/ZIP datasets in `ml/data/`.

See also: [ARCHITECTURE.md](file:///c:/Users/akm45/OneDrive/Desktop/cap205/ARCHITECTURE.md), [TESTING_REPORT.md](file:///c:/Users/akm45/OneDrive/Desktop/cap205/docs/TESTING_REPORT.md), [DEMO_SCRIPT.md](file:///c:/Users/akm45/OneDrive/Desktop/cap205/docs/DEMO_SCRIPT.md), and [KNOWN_LIMITATIONS.md](file:///c:/Users/akm45/OneDrive/Desktop/cap205/docs/KNOWN_LIMITATIONS.md).
