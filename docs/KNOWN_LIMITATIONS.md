# Known Limitations & Synopsis Deviations — Adaptive Learning System

This document provides a transparent academic record of prototype limitations and deviations from the initial CAP205 project synopsis.

---

## 1. Approved / Practical Synopsis Deviations

| Area | Original Synopsis Plan | Actual Prototype Implementation | Rationale |
| :--- | :--- | :--- | :--- |
| **Frontend Stack** | React SPA | HTML5, CSS3, Vanilla JavaScript (ES Modules), Fetch API | Zero build toolchain, simpler viva explanation, 100% offline local asset bundling (`chart.umd.min.js`, `lucide.min.js`). |
| **Database Engine** | PostgreSQL | SQLite (`adaptive_learning.db`) via SQLAlchemy with `PRAGMA foreign_keys=ON` | PostgreSQL and Docker were not installed on the target environment; SQLite provides zero-setup persistence while keeping ORM portability. |
| **Containerization** | Docker / Docker Compose | Deferred (template `Dockerfile` and `docker-compose.yml` retained for reference only) | Target Windows machine has no Docker runtime; `setup.bat` and `start.bat` provide direct one-click execution. |
| **At-Risk Target Source** | Unified platform at-risk prediction | Separated into (a) OULAD Random Forest demo and (b) Live Rule-Based Support Indicators | OULAD features (`total_vle_clicks_60d`, `assessments_missed_due_60d`, etc.) do not exist in the quiz-centric prototype schema. |

---

## 2. Machine Learning & Knowledge Tracing Limitations

1. **BKT ASSISTments ROC-AUC Below Target (`0.6783 < 0.75`):**
   - `backend/app/ml/bkt.py` uses fixed initial prototype parameters ($P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$).
   - Evaluated without parameter fitting across **251,405** chronological interactions (`4,151` students, `101` skills) in `assistments_2009_2010.csv`, BKT achieved **ROC-AUC = 0.6783** and **Brier Score = 0.2226** (`ml/results/bkt_assistments_evaluation.json`).
   - Fitting per-skill parameters (e.g., via Expectation-Maximization / pyBKT) was kept out of scope for the undergraduate prototype and remains key future work.

2. **OULAD Model Not Directly Applicable to Live Platform Students:**
   - The trained Random Forest model (`ml/artifacts/oulad_risk_model.joblib`, test `ROC-AUC = 0.7956`, `Accuracy = 73.87%`) expects 7 Day-60 VLE and module assessment features derived from OULAD.
   - Live platform students only generate quiz attempt counts, response accuracy, and BKT mastery. Feeding quiz stats into OULAD features would be invalid, so live students instead receive transparent rule-based support indicators (`backend/app/services/support_indicators.py`).

3. **Uncalibrated Classifier Probabilities & Illustrative Thresholds:**
   - Random Forest `predict_proba()` outputs are uncalibrated probabilities.
   - Risk categories (`< 0.40` Low, `0.40–0.69` Moderate, `>= 0.70` High) and BKT difficulty bands (`< 0.40` Easy, `0.40–0.74` Medium, `>= 0.75` Hard) are illustrative academic prototype thresholds rather than empirically validated institutional cutoffs.

4. **OULAD Held-Out Example Interpretation:**
   - `ml/results/oulad_demo_examples.json` contains 12 real held-out OULAD test records (`OULAD-TEST-01` to `OULAD-TEST-12`). As with any probabilistic classifier (`73.87%` test accuracy), individual moderate-risk records may show mixed outcomes (e.g., `OULAD-TEST-05` has predicted `0.5177` Moderate Risk while `actual_final_result` is `Pass`). Modifying inputs in the UI triggers a clear warning that the record is now a synthetic/what-if input.

---

## 3. Prototype Functional & Operational Limitations

1. **Question Bank Size:** Sample content includes 135 MCQs across 3 courses and 9 topics (5 easy, 5 medium, 5 hard per topic). Repeatedly taking the same topic re-samples from those 15 questions; fallback logic selects the nearest available difficulty if a difficulty bucket is exhausted within a session.
2. **Simulated Learner Profiles:** Simulated learner accounts created by `ml/scripts/create_demo_db.py` (`sim_strong@als.test`, `sim_struggling@als.test`, `sim_mixed@als.test`) execute genuine API quiz calls to populate teacher analytics, but represent synthetic prototype test behavior rather than real classroom field studies.
3. **Authentication & Security Scope:** Implemented with `bcrypt`, `HttpOnly` JWT cookies, double-submit `X-CSRF-Token` validation, and server-side RBAC (`student`, `teacher`, `admin`). Password reset via email, MFA, rate limiting, and TLS/HTTPS termination (`COOKIE_SECURE=true`) are deferred as production-grade features.
4. **No Automated CI/CD Pipeline:** Testing is executed locally via Pytest (`backend/tests`) and headless Chrome CDP checks rather than remote cloud CI runners.

