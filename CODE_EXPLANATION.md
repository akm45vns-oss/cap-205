# Code Explanation (Phases 1–7) — Adaptive Learning System

This document explains the implemented codebase in clear, concise technical English for undergraduate BCA project presentation and viva preparation.

## 1. Configuration, Server & Database (`backend/app/`)
- **`config.py`:** Uses Pydantic `BaseSettings` to load settings from `.env` if present, defaulting to local SQLite (`adaptive_learning.db`) in the project root so no external database installation is needed.
- **`database.py`:** Configures the SQLAlchemy engine, enforces `PRAGMA foreign_keys=ON` on every SQLite connection, defines `init_db()` (plus safe `ALTER TABLE` migration for Phase 4 columns), and provides `check_database_connection()` for `/api/health`.
- **`main.py`:** Registers the 5 API routers (`auth`, `admin`, `teacher`, `student`, `quiz`), provides `GET /api/health` and `GET /api/model-summary`, and mounts the static `frontend/` assets and read-only `ml/results/` charts on the same origin.

## 2. Security & Authentication (`backend/app/utils/security.py`, `backend/app/routers/auth.py`)
- **`hash_password` / `verify_password`:** Hashes plaintext passwords with `bcrypt` and salted verification; password hashes are never returned in `UserOut` schemas.
- **`POST /api/auth/register`:** Always sets `role="student"` server-side regardless of payload input, preventing privilege escalation.
- **JWT & Cookies:** `create_access_token()` signs user ID and role; `set_auth_cookies()` sets an `HttpOnly` `access_token` cookie and a readable `csrf_token` cookie checked by `verify_csrf()` via `X-CSRF-Token`.
- **Access Control:** `get_current_user()` rejects missing/invalid tokens and deactivated users (`is_active == False`), while `require_role()` blocks unauthorized cross-role requests with HTTP `403`.

## 3. Course, Topic, Question & Quiz Engine (`backend/app/routers/`, `backend/app/services/quiz_engine.py`)
- **Teacher Course & Question CRUD (`routers/teacher.py`):** Allows teachers to manage only their own courses, topics, and 4-option MCQs (`Course.teacher_id == teacher.id`). Pydantic validators enforce 4 options with exactly 1 correct answer.
- **Student Browsing & Enrollment (`routers/student.py`):** Students view courses, enroll idempotently (`UniqueConstraint` on `(student_id, course_id)`), review quiz history, and fetch `/api/student/progress`.
- **Quiz Security & Integrity (`routers/quiz.py`):**
  - `QuestionStudentOut` omits `is_correct` and `explanation` so students cannot inspect answers in browser DevTools before submission.
  - `POST /api/quizzes/{session_id}/answer` verifies session ownership, rejects duplicate submissions for the same question (`409 Conflict` backed by `uq_session_question_attempt`), grades correctness server-side, updates `StudentMastery`, stores `Attempt`, and selects the next question dynamically.

## 4. Bayesian Knowledge Tracing & Recommendations (`backend/app/ml/bkt.py`, `services/recommendations.py`)
- **`bkt.py`:** Implements standard 4-parameter BKT ($P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$) to compute posterior mastery after each right or wrong answer, applies learning transition $T$, and maps mastery to difficulty (`<0.40` -> `easy`, `0.40–0.74` -> `medium`, `>=0.75` -> `hard`).
- **`quiz_engine.py`:** Picks one unseen question at the target difficulty; if exhausted within the session, picks the nearest available difficulty and returns a human-readable `recommendation_reason`.
- **`recommendations.py`:** Ranks topics by priority: weak attempted (`<0.40`), unattempted, moderate (`0.40–0.74`), then strong (`>=0.75`).

## 5. At-Risk ML Pipeline & Live Support (`backend/app/ml/risk_predictor.py`, `services/support_indicators.py`)
- **`risk_predictor.py`:** Loads `ml/artifacts/oulad_risk_model.joblib` (trained via `ml/scripts/train_oulad.py` on OULAD Day-60 features), validates the 7 numerical inputs, computes `predict_proba()`, assigns illustrative risk labels (`<0.40` Low, `0.40–0.69` Moderate, `>=0.70` High), and raises `ModelArtifactNotFoundError` (HTTP `503`) if the artifact is missing.
- **`support_indicators.py`:** Computes transparent rule-based indicators for live students from SQLite quiz attempts and BKT mastery (`Insufficient data` if `< 3` attempts, `Needs Support` if `< 40%` mastery or low accuracy, else `On Track`).

## 6. Offline-Ready Frontend (`frontend/`)
- **`frontend/assets/vendor/`:** Bundles `chart.umd.min.js` (v4.4.6) and `lucide.min.js` (v0.460.0) locally so zero external CDN calls are required.
- **`frontend/js/`:** Modular ES scripts (`api.js`, `main.js`, `auth.js`, `student.js`, `quiz.js`, `teacher.js`, `admin.js`) using Fetch API with `credentials: "same-origin"` and `X-CSRF-Token` headers, safe DOM construction (`createElement`/`textContent` rather than raw HTML interpolation for dynamic data), and responsive CSS (`style.css`, `dashboard.css`, `responsive.css`).
