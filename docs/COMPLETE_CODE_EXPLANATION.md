# Complete Code Explanation — Adaptive Learning System (BCA Viva Guide)

This guide explains every major frontend, backend, database, and machine learning module in simple, accurate technical English so a third-semester BCA AI/ML student can understand and defend the codebase independently.

---

## 1. Frontend Architecture (`frontend/`)

### 1.1 HTML Page Structure (`frontend/*.html`, `student/*.html`, `teacher/*.html`, `admin/*.html`)
- **What it does:** Provides separate, semantic HTML5 pages for public visitors (`index.html`, `about.html`, `login.html`, `register.html`) and authenticated portals (`student/`, `teacher/`, `admin/`).
- **Why it is required:** Separates each user role's workflow cleanly without needing a JavaScript SPA build system (no React/Webpack/Vite).
- **Important files:** `index.html`, `student/quiz.html`, `student/results.html`, `teacher/dashboard.html`, `teacher/risk-alerts.html`, `admin/dashboard.html`.
- **Input / Processing / Output:** Static HTML loads CSS stylesheets, local vendor scripts (`/assets/vendor/lucide.min.js`, `/assets/vendor/chart.umd.min.js`), and page-specific ES modules (`type="module"`), which hydrate DOM placeholders via API calls.
- **Simple Example:** `student/quiz.html` renders `#quiz-progress-label`, `#quiz-mastery-badge`, `#quiz-options`, and `#answer-feedback`; `js/quiz.js` populates them dynamically as each question arrives.

### 1.2 CSS Styling & Responsiveness (`frontend/css/style.css`, `dashboard.css`, `auth.css`, `responsive.css`)
- **What it does:** Defines CSS custom properties (`--color-navy-900: #0b1f3a`, `--color-bg-page: #f8fafc`), reusable card/badge/button styles, sidebar dashboard grid layouts, and mobile media queries (`@media (max-width: 900px)` and `768px`).
- **Why it is required:** Ensures consistent academic SaaS visual design and prevents horizontal scrolling on phones (`375x812`).
- **Processing Logic:** `.stats-grid` uses `repeat(auto-fit, minmax(190px, 1fr))` and grid children set `min-width: 0` so tables and charts shrink properly inside mobile containers.

### 1.3 JavaScript Fetch API & Communication (`frontend/js/api.js`, `auth.js`, `main.js`)
- **What it does:** Centralizes all HTTP requests to `/api/*` using the browser's `fetch()` API.
- **Why it is required:** Automatically sends same-origin `HttpOnly` cookies (`credentials: "same-origin"`), attaches the `X-CSRF-Token` header on mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`), and converts HTTP error payloads (`data.detail`) into readable JavaScript `Error` messages.
- **Important Functions:** `apiRequest(endpoint, options)`, `getCookie(name)`, `fetchSystemHealth()`, `fetchModelSummary()`.
- **Input:** API path (e.g., `"/quizzes/5/answer"`) and optional JSON body.
- **Output:** Parsed JSON response from FastAPI.
- **Simple Example:** When a student clicks "Submit Answer", `submitQuizAnswer(sessionId, payload)` reads `csrf_token` from `document.cookie`, sends it in `X-CSRF-Token`, and receives instant BKT feedback JSON.

---

## 2. Backend Core & Database (`backend/app/`)

### 2.1 FastAPI Entry Point (`backend/app/main.py`)
- **What it does:** Initializes the FastAPI app, registers 5 API routers, exposes `/api/health` and `/api/model-summary`, and mounts static frontend folders and `/ml-results/`.
- **Why it is required:** Serves both the REST API and HTML/CSS/JS frontend from the same origin (`http://127.0.0.1:8000`), avoiding CORS cookie issues.
- **Important Functions:** `lifespan()` (calls `init_db()` on startup), `health_check()`, `get_model_summary()`.
- **Output:** JSON health/model responses, Swagger UI (`/docs`), and static files.

### 2.2 SQLite Database & Safe Migration (`backend/app/database.py`, `config.py`)
- **What it does:** Configures SQLAlchemy engine for `adaptive_learning.db`, enables `PRAGMA foreign_keys=ON` on every SQLite connection, and creates/migrates tables on startup.
- **Why it is required:** SQLite disables foreign-key cascade enforcement by default; enabling `PRAGMA foreign_keys=ON` guarantees referential integrity.
- **Important Functions:** `_enable_sqlite_foreign_keys()`, `get_db()`, `init_db()`, `_migrate_sqlite_phase4()`, `check_database_connection()`.
- **Simple Example:** `get_db()` yields a `SessionLocal` database session to each FastAPI route and closes it in a `finally` block even if an error occurs.

### 2.3 SQLAlchemy ORM Models (`backend/app/models/user.py`, `course.py`, `quiz.py`)
- **What it does:** Maps Python classes to the 9 SQLite tables: `User`, `Course`, `Topic`, `Enrollment`, `Question`, `QuestionOption`, `QuizSession`, `Attempt`, and `StudentMastery`.
- **Why it is required:** Lets Python query and update relational tables safely using typed objects instead of raw SQL strings, preventing SQL injection.
- **Key Constraints:** `uq_student_course_enrollment` (no duplicate enrollments), `uq_session_question_attempt` (blocks duplicate answer submissions), `uq_student_topic_mastery` (one BKT mastery row per student+topic).

---

## 3. Authentication & Security (`backend/app/utils/security.py`, `routers/auth.py`)

- **What it does:** Hashes passwords with `bcrypt`, signs and verifies `HS256` JWT tokens in `HttpOnly` cookies, checks `X-CSRF-Token` headers, and enforces Role-Based Access Control (RBAC).
- **Why it is required:** Keeps passwords unreadable in SQLite, hides JWTs from JavaScript XSS (`HttpOnly`), stops cross-site request forgery, and blocks unauthorized role access.
- **Important Functions:**
  - `hash_password(plain)` / `verify_password(plain, hash)`
  - `create_access_token(user_id, role)` / `decode_access_token(token)`
  - `set_auth_cookies(response, token)` / `verify_csrf()`
  - `get_current_user()` / `require_role(*allowed_roles)`
- **Input → Processing → Output:** Email & password → verify bcrypt hash + `is_active` → set `access_token` (`HttpOnly`) & `csrf_token` cookies + return `UserOut` (never `password_hash`).
- **Simple Example:** If a student calls `GET /api/teacher/analytics`, `require_role("teacher")` checks `current_user.role != "teacher"` and immediately raises HTTP `403 Forbidden`.

---

## 4. Course, Question Bank & Adaptive Quiz Engine

### 4.1 Course & Question Management (`backend/app/routers/teacher.py`, `student.py`, `schemas/quiz.py`)
- **What it does:** Lets teachers create/edit their own courses, topics, and 4-option MCQs, and lets students browse courses and enroll.
- **Why it is required:** Enforces ownership (`Course.teacher_id == teacher.id`) and validates that every MCQ has exactly 4 options and 1 correct option via Pydantic `@model_validator`.
- **Security Detail:** `QuestionStudentOut` and `QuestionOptionStudentOut` intentionally omit `is_correct` and `explanation` so students cannot inspect answers in Network DevTools before submitting.

### 4.2 Bayesian Knowledge Tracing (`backend/app/ml/bkt.py`)
- **What it does:** Estimates a student's mastery probability `P(L)` in `[0.0, 1.0]` for a topic using 4 parameters (`P(L0)=0.20`, `P(T)=0.10`, `P(G)=0.20`, `P(S)=0.10`).
- **Important Functions:**
  - `update_mastery(prior, is_correct)` — applies Bayes' theorem for Correct/Incorrect observation, then applies learning transition `posterior + (1 - posterior) * P(T)`.
  - `predict_correctness(mastery)` — computes `p*(1-S) + (1-p)*G`.
  - `recommend_difficulty(mastery)` — returns `"easy"` (`<0.40`), `"medium"` (`0.40–0.74`), or `"hard"` (`>=0.75`).
- **Simple Example:** `update_mastery(0.20, True)` returns `0.576471`, causing `recommend_difficulty(0.5765)` to return `"medium"`.

### 4.3 Adaptive Quiz Engine (`backend/app/services/quiz_engine.py`, `routers/quiz.py`)
- **What it does:** Runs 5-question adaptive quizzes one question at a time.
- **Important Functions:** `select_next_question(db, topic_id, mastery, exclude_question_ids)` and `submit_quiz_answer()` in `routers/quiz.py`.
- **Processing Logic:**
  1. On `POST /api/quizzes/start`, loads current `StudentMastery` (or default `0.20`), picks 1 question at target difficulty, and stores its ID in `QuizSession.assigned_question_ids`.
  2. On `POST /api/quizzes/{session_id}/answer`, verifies session ownership, rejects duplicate submissions (`409`), grades correctness from `QuestionOption.is_correct`, updates `StudentMastery` and `Attempt`, and selects the next unseen question using updated mastery (falling back via `DIFFICULTY_FALLBACK_ORDER` if a bucket is empty).
- **Output:** `AnswerFeedbackOut` containing `is_correct`, `explanation`, `mastery_before`, `mastery_after`, `next_difficulty`, and `recommendation_reason`.

### 4.4 Personalised Recommendations (`backend/app/services/recommendations.py`)
- **What it does:** Ranks all topics in a student's enrolled courses using `build_student_recommendations(db, student_id)`.
- **Processing Logic:** Assigns priority 1 to Weak attempted topics (`<0.40`), priority 2 to Unattempted topics, priority 3 to Moderate (`0.40–0.74`), and priority 4 to Strong (`>=0.75`).

---

## 5. OULAD Machine Learning & Teacher Analytics

### 5.1 OULAD Training Pipeline (`ml/scripts/train_oulad.py`)
- **What it does:** Loads 5 OULAD CSVs, excludes `6,232` early withdrawals (`date_unregistration <= 60`), computes 7 Day-60 features across `26,353` usable records (`23,983` unique students), splits 80/20 using `GroupShuffleSplit` by `id_student`, and runs 5-fold `GroupKFold` CV comparing Logistic Regression (`0.7966` CV AUC) vs. Random Forest (`0.8128` CV AUC).
- **Why it is required:** Prevents student and temporal data leakage while saving `ml/artifacts/oulad_risk_model.joblib`, `oulad_evaluation.json`, `oulad_demo_examples.json`, and 3 PNG charts.

### 5.2 Runtime Risk Predictor (`backend/app/ml/risk_predictor.py`)
- **What it does:** Loads `oulad_risk_model.joblib` into cache, validates the 7 numerical Day-60 features (`validate_oulad_features()`), preserves missing scores/activity as `NaN` for the pipeline's `SimpleImputer(median)`, runs `predict_proba()`, and maps probabilities via `categorize_risk()` (`<0.40` Low, `0.40–0.69` Moderate, `>=0.70` High).
- **Output:** JSON with `model_name`, `risk_probability`, `risk_category`, and prototype disclaimer (or HTTP `503` if the artifact is missing).

### 5.3 Live Support Indicators & Teacher Dashboards (`services/support_indicators.py`, `frontend/js/teacher.js`)
- **What it does:** Computes rule-based support status (`Insufficient data` for `<3` attempts, `Needs Support` for `<40%` mastery or low accuracy, else `On Track`) from live SQLite quiz data, and renders the Student–Topic Mastery Heatmap (`teacher/dashboard.html`) and OULAD Risk Demo (`teacher/risk-alerts.html`).
- **Why it is required:** Keeps live platform students strictly separated from the OULAD Day-60 ML model because OULAD VLE features do not exist in the quiz prototype.

