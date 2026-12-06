# Testing & Verification Report — Adaptive Learning System (Phase 7)

**Date:** 2026-11-29  
**Environment:** Windows 11, Python 3.14.4 (`.venv`), SQLite (`adaptive_learning.db`), FastAPI + Uvicorn, Headless Google Chrome CDP (`1280x820` & `375x812`)

---

## 1. Automated Pytest Suite Results

Command executed:
```powershell
$env:PYTHONPATH="backend"
.\.venv\Scripts\pytest.exe -c backend\pytest.ini backend\tests -v
```

| Metric | Recorded Result |
| :--- | :--- |
| **Total Tests Collected** | `25` |
| **Passed** | `25` |
| **Failed** | `0` |
| **Skipped** | `0` |
| **Warnings** | `1` (`StarletteDeprecationWarning` on third-party `fastapi.testclient` `httpx` import) |
| **Execution Duration** | `24.29s` (final post-cleanup run) |

Test modules covered:
- `backend/tests/test_health.py` (7 tests): Health check JSON & SQLite connectivity, landing/about HTML pages, CSS/JS/local vendor asset serving, `/api/model-summary`, Swagger `/docs`, default SQLite config.
- `backend/tests/test_auth.py` (6 tests): Student registration, duplicate email `409`, valid/invalid login, `/api/auth/me` & CSRF logout, RBAC `403`, cross-session SQLite persistence.
- `backend/tests/test_courses_and_quiz.py` (3 tests): Teacher course/topic/question CRUD & 4-option validation, cross-teacher `403` isolation, enrollment uniqueness, server-side answer grading, pre-submission answer hiding, duplicate submission `409`.
- `backend/tests/test_bkt_and_adaptive.py` (4 tests): Exact hand-calculated BKT posterior/transition formulas, `[0, 1]` bounds & difficulty thresholds, dynamic adaptive difficulty selection + nearest-difficulty fallback, teacher analytics ownership isolation.
- `backend/tests/test_oulad_and_risk.py` (5 tests): 7-feature OULAD validation + `NaN` imputation support, risk thresholds (`<0.40`, `0.40–0.69`, `>=0.70`), missing Joblib `ModelArtifactNotFoundError` & HTTP `503` check, RBAC + live support indicators, real saved `oulad_risk_model.joblib` inference check.

---

## 2. Functional, Security & Offline Verification Matrix (26 Test Cases)

| Test ID | Feature | Test Scenario | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Public Pages | Open `/`, `/about.html`, `/login.html`, `/register.html` | HTTP `200`, valid navigation & local assets | All 4 pages returned `200`, 0 missing `href`/`src` links across 17 HTML files | **Pass** |
| **TC-02** | System Health | Query `GET /api/health` | `status="healthy"`, `database.connected=true` | `200 OK`, `SQLite connection successful` | **Pass** |
| **TC-03** | Student Registration | `POST /api/auth/register` with new email & `role="admin"` payload | Account created, server forces `role="student"` | `201 Created`, returned `user.role="student"` | **Pass** |
| **TC-04** | Duplicate Email | Register again with existing email | Reject with `409 Conflict` | `409` verified in `test_auth.py` | **Pass** |
| **TC-05** | Invalid Credentials | Login with wrong password | Reject with `401 Unauthorized` | `401` verified in `test_auth.py` | **Pass** |
| **TC-06** | Role Login & Redirects | Log in as `student@als.test`, `teacher@als.test`, `admin@als.test` | `200 OK`, `HttpOnly` JWT cookie, role dashboard redirect | Redirects to `/student/`, `/teacher/`, `/admin/dashboard.html` | **Pass** |
| **TC-07** | Logout & CSRF | `POST /api/auth/logout` with & without `X-CSRF-Token` | Rejected `403` without CSRF; clears cookies with CSRF | Verified (`403` missing CSRF on POST; `200` with token) | **Pass** |
| **TC-08** | RBAC Enforcement | Student calls `/api/teacher/analytics`; Teacher calls `/api/admin/users` | Reject both with `403 Forbidden` | Both returned `403 Forbidden` | **Pass** |
| **TC-09** | Deactivated Account | Admin sets `is_active=false`; target user calls `/api/auth/me` and logs in | Protected call rejected `401`; login rejected `403` | `/api/auth/me` returned `401`; login returned `403` | **Pass** |
| **TC-10** | Invalid JWT Rejection | Call `/api/auth/me` with forged `access_token=invalid.jwt.token` | Reject with `401 Unauthorized` | Returned `401 Unauthorized` | **Pass** |
| **TC-11** | Password Hash Privacy | Inspect `/api/auth/me` and `/api/admin/users` JSON payloads | No `password_hash` or `password` fields present | Confirmed only `id`, `full_name`, `email`, `role`, `is_active`, `created_at` | **Pass** |
| **TC-12** | Course Ownership | Teacher B attempts `PUT /api/teacher/courses/1` (owned by Teacher A) | Reject with `403 Forbidden` | Returned `403 Forbidden` | **Pass** |
| **TC-13** | Quiz Ownership | Student B calls `GET /api/quizzes/{session_id}` belonging to Student A | Reject with `403 Forbidden` | Returned `403 Forbidden` | **Pass** |
| **TC-14** | Course & Topic Browse | Student views courses, enrolls, opens course detail page | 3 seeded courses, 9 topics, mastery badges shown | Confirmed `135` MCQs across `3` courses & `9` topics | **Pass** |
| **TC-15** | Pre-Submit Security | Fetch `GET /api/quizzes/{session_id}` before answering | No `is_correct` or `explanation` keys exposed | Verified omitted from `QuestionStudentOut` | **Pass** |
| **TC-16** | Duplicate Answer Block | Submit same `question_id` twice in one session | Second submission returns `409`; mastery updated once | Returned `409 Conflict`; BKT mastery untouched on retry | **Pass** |
| **TC-17** | BKT Scenario A (Strong) | 5/5 correct answers on fresh Topic 1 (`demo_strong@als.test`) | Mastery increases monotonically; difficulty `easy→medium→hard` | `0.2000→0.5765→0.8737→0.9720→0.9943→0.9988`; `easy→medium→hard→hard→hard` | **Pass** |
| **TC-18** | BKT Scenario B (Struggle) | 0/5 correct answers on fresh Topic 1 (`demo_struggle@als.test`) | Mastery drops; stays `easy`; weak recommendation flagged | `0.2000→0.1273→0.1161→0.1145→0.1143→0.1143`; `easy` throughout | **Pass** |
| **TC-19** | BKT Scenario C (Mixed) | `[F, F, T, T, T]` on fresh Topic 1 (`demo_mixed@als.test`) | Mastery drops then recovers; difficulty adapts `easy→medium→hard` | `0.2000→0.1273→0.1161→0.4344→0.7980→0.9521`; `easy→easy→easy→medium→hard` | **Pass** |
| **TC-20** | Quiz Results & Chart | Complete quiz & open `/student/results.html` | Score, mastery progression Chart.js plot, explanations rendered | Chart.js rendered locally, difficulty trail & explanations shown | **Pass** |
| **TC-21** | Teacher Heatmap & Support | Teacher opens `/teacher/dashboard.html` & `/teacher/risk-alerts.html` | Cohort accuracy, colour-coded BKT heatmap, `<40%` support rules | Confirmed red/amber/green cells & rule-based `Needs Support` badges | **Pass** |
| **TC-22** | OULAD Risk Predictions | `POST /api/teacher/oulad-predict` on Low, Moderate, High held-out rows | Valid probabilities `[0,1]` matching Low/Moderate/High thresholds | `OULAD-TEST-09`: `0.3796` (Low); `05`: `0.5177` (Moderate); `01`: `0.9555` (High) | **Pass** |
| **TC-23** | Missing Model Handling | Predict with missing `.joblib` artifact path | Raises `ModelArtifactNotFoundError` / HTTP `503` | Verified `503` & clear error message in `test_oulad_and_risk.py` | **Pass** |
| **TC-24** | Modified Input Warning | Edit `feat-clicks` in UI on `teacher/risk-alerts.html` | Warning banner highlights modified what-if input vs original row | `#oulad-input-modified-note` visible upon edit | **Pass** |
| **TC-25** | Mobile Responsiveness | Chrome CDP `375x812` & `1280x820` across all 11 portals/pages | `scrollWidth <= innerWidth` on all desktop & mobile pages | `11/11` pages `desktopOk=true` and `375/375` mobile (`0` horizontal overflow) | **Pass** |
| **TC-26** | Offline Operation | Headless Chrome with `--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1` | 0 external requests, 0 failed assets, 0 console errors | `externalRequests: []`, `failedRequests: []`, `consoleErrors: []` | **Pass** |

---

## 3. Verified ML & BKT Evaluation Metrics (Read from Saved JSONs)

### OULAD Day-60 Risk Prediction (`ml/results/oulad_evaluation.json`)
- **Usable Records:** `26,353` (`23,983` unique students; `6,232` early withdrawals `<= Day 60` excluded)
- **Train / Held-Out Split:** `21,064` train / `5,289` test (`GroupShuffleSplit` by `id_student`)
- **Cross-Validation (5-Fold `GroupKFold` ROC-AUC):** Logistic Regression = `0.7966`, Random Forest = `0.8128`

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Confusion Matrix `[[TN, FP], [FN, TP]]` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Logistic Regression** | `0.7158` (`71.58%`) | `0.7305` (`73.05%`) | `0.5075` (`50.75%`) | `0.5989` (`59.89%`) | `0.7763` | `[[2664, 414], [1089, 1122]]` |
| **Random Forest (Selected)** | `0.7387` (`73.87%`) | `0.7354` (`73.54%`) | `0.5857` (`58.57%`) | `0.6521` (`65.21%`) | `0.7956` | `[[2612, 466], [916, 1295]]` |

*Confusion Matrix Arithmetic Audit (Recalculated Directly from Saved `confusion_matrix` Counts):*
- Random Forest (`Total = 2612 + 466 + 916 + 1295 = 5289`):
  - Accuracy = `(1295 + 2612) / 5289 = 0.7387` (Exact match)
  - Precision = `1295 / (1295 + 466) = 0.7354` (Exact match)
  - Recall = `1295 / (1295 + 916) = 0.5857` (Exact match)
  - F1 = `2 * 0.7353776 * 0.5857078 / (0.7353776 + 0.5857078) = 0.6521` (Exact match)

### ASSISTments BKT Benchmark (`ml/results/bkt_assistments_evaluation.json`)
- **Dataset:** `assistments_2009_2010.csv`
- **Scale:** `251,405` chronological interactions (`4,151` unique students, `101` unique skills)
- **Fixed Prototype Parameters:** $P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$
- **ROC-AUC:** `0.6783` *(explicitly noted as **below** the original `0.75` synopsis target because parameters are fixed prototype defaults rather than fitted per skill)*
- **Brier Score:** `0.2226`

