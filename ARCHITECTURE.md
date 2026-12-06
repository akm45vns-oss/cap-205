# System Architecture — Adaptive Learning System

## 1. Architectural Overview

The Adaptive Learning System uses a **monolithic, same-origin web architecture** built for clarity, offline academic demonstration, and easy explanation during BCA viva. A single **FastAPI** server serves both the REST API (`/api/*`) and the static **HTML5 / CSS3 / Vanilla JavaScript** frontend, with locally bundled `Chart.js` and `Lucide Icons`.

```mermaid
flowchart LR
    Browser["Browser (HTML5 / CSS3 / Vanilla JS + Local Chart.js & Lucide)"] -->|"Same-Origin Fetch API + HttpOnly JWT Cookie + CSRF Header"| FastAPI["FastAPI Application (backend/app/main.py)"]
    FastAPI -->|"Static Files (/, /about.html, /student, /teacher, /admin, /assets/vendor)"| Frontend["frontend/"]
    FastAPI -->|"SQLAlchemy ORM + PRAGMA foreign_keys=ON"| SQLite[("SQLite (adaptive_learning.db)")]
    FastAPI -->|"BKT Mastery & Adaptive Question Engine"| BKT["backend/app/ml/bkt.py & quiz_engine.py"]
    FastAPI -->|"OULAD Day-60 Risk Prediction Demo"| ML["ml/artifacts/oulad_risk_model.joblib"]
    FastAPI -->|"Read-Only Plots & Saved Eval Metrics"| MLRes["ml/results/ (/ml-results/*)"]
```

## 2. Synopsis Deviations & Practical Decisions

| Area | Original Synopsis Plan | Implemented Prototype | Reason |
| :--- | :--- | :--- | :--- |
| **Frontend** | React SPA | HTML5, CSS3, Vanilla JS | Zero build step, simpler viva walkthrough, 100% offline local asset loading. |
| **Database** | PostgreSQL | SQLite (`adaptive_learning.db`) | PostgreSQL and Docker were not installed locally; SQLite runs out-of-the-box with Python while preserving SQLAlchemy ORM portability. |
| **Deployment** | Docker Compose | Local Windows launchers (`setup.bat`, `start.bat`) | `Dockerfile` and `docker-compose.yml` remain reference templates; local demonstration runs directly via `.venv` and Uvicorn. |
| **At-Risk ML** | Live student risk model | Separated: OULAD Random Forest Demo + Rule-Based Live Support | OULAD relies on Day-60 VLE clickstreams and module deadlines not present in the quiz prototype. |

## 3. Authentication & Role-Based Access Control (RBAC)

- **Password Hashing:** `bcrypt` hashes passwords with a per-user random salt (`backend/app/utils/security.py`).
- **JWT in `HttpOnly` Cookies:** Login and student registration issue a signed JWT (`sub` = user ID, `role`, `exp`) inside an `HttpOnly` `access_token` cookie (`localStorage` is never used).
- **Double-Submit CSRF Protection:** Authenticated mutating endpoints verify that the `X-CSRF-Token` request header matches the `csrf_token` cookie.
- **Server-Side RBAC:** `get_current_user()` verifies JWT signature and active user status (`is_active == True`); `require_role()` enforces `"student"`, `"teacher"`, or `"admin"` access, plus resource ownership checks for courses and quiz sessions.

## 4. Adaptive Learning & Analytics Modules

- **Bayesian Knowledge Tracing (`backend/app/ml/bkt.py`):** Maintains per-student, per-topic mastery probability using $P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$.
- **Dynamic Quiz Engine (`backend/app/services/quiz_engine.py`):** Serves one question at a time (`easy` for mastery `< 0.40`, `medium` for `0.40–0.74`, `hard` for `>= 0.75`), falling back gracefully if a difficulty bucket runs empty.
- **Live Learning Support (`backend/app/services/support_indicators.py`):** Evaluates real platform students using transparent rules (`< 40%` mastery, low accuracy, repeated errors, or `"Insufficient data"` under 3 attempts).
- **OULAD ML Pipeline (`ml/scripts/train_oulad.py` & `backend/app/ml/risk_predictor.py`):** Loads the saved Random Forest Scikit-learn pipeline (`ml/artifacts/oulad_risk_model.joblib`) to predict Day-60 academic risk on validated OULAD features (`GET /api/teacher/risk-overview`, `POST /api/teacher/oulad-predict`).
