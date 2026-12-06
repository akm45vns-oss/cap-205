# Academic Presentation — Adaptive Learning System (15 Slides)

**Course:** CAP205 — Next Gen Computing Project I | **University:** Lovely Professional University (School of Computer Applications)  
*(Note: `python-pptx` is not installed in the project environment, so complete slide decks, visual references, and speaker notes are structured below for direct PowerPoint/Google Slides transfer.)*

---

## Slide 1: Title & Project Team
- **Title:** Adaptive Learning System: An AI-Driven Platform for Personalised Learning through Knowledge Tracing and Learner Analytics
- **Programme:** Bachelor of Computer Applications (BCA) — Section D1P2514, Group 1
- **Team Members:**
  - Ayush Kumar Maurya (`12522247`)
  - Sujal Jaiswal (`12523811`)
  - Krishana Kumar Koushal (`12503786`)
- **Faculty Mentor:** Dr. Ramandeep Kaur
- **Speaker Notes:** Welcome the evaluation panel, introduce the CAP205 project title, team members, and explain that this presentation covers our working offline prototype, AI/ML models, verified test results, and live demonstration.

---

## Slide 2: Problem Statement
- **Static Quizzes:** Conventional LMS platforms give every student identical questions regardless of skill level.
- **Marks ≠ Mastery:** Raw percentage scores cannot separate lucky guessing from true conceptual mastery.
- **Blind Spots for Teachers:** Instructors lack topic-by-topic cohort visibility to spot struggling learners early.
- **Late Intervention:** Academic failure/withdrawal risk is often noticed only after summative exams.
- **Speaker Notes:** Explain why traditional quiz platforms fail beginners (too hard) and strong learners (too easy), motivating the need for real-time knowledge tracing and early analytics.

---

## Slide 3: Project Objectives
- Estimate per-topic mastery using **Bayesian Knowledge Tracing (BKT)**.
- Dynamically adapt question difficulty (`Easy` → `Medium` → `Hard`) after every answer.
- Generate prioritised personalised topic recommendations (`Weak`, `Unattempted`, `Moderate`, `Strong`).
- Provide teacher analytics: **Student–Topic Mastery Heatmap** & **Live Learning Support Indicators**.
- Demonstrate early at-risk classification using a leakage-safe **OULAD Random Forest** pipeline.
- Deliver a secure, **100% offline-ready** Windows prototype with one-click startup.
- **Speaker Notes:** Highlight that every objective listed here corresponds to an implemented and verified module in our repository.

---

## Slide 4: Existing Solutions & Research Gap
| Feature | Traditional LMS (Moodle) | Commercial ITS | CAP205 Prototype |
| :--- | :--- | :--- | :--- |
| Adaptive Difficulty | Manual / Rare | Yes (Proprietary) | **Per-Question BKT** |
| Topic Mastery Model | Raw Score Only | Black-Box | **Transparent 4-Param BKT** |
| Early Risk ML | External Plugin | Cloud-Only | **Leakage-Safe Day-60 RF Demo** |
| Offline College Demo | Complex Setup | No | **One-Click `start.bat`** |
- **Research Gap:** Many student ML prototypes suffer from data leakage or mix incompatible dataset features with live app metrics. Our design keeps them cleanly separated.
- **Speaker Notes:** Point out how our prototype bridges educational theory (BKT + OULAD) with clean, explainable software engineering.

---

## Slide 5: Proposed System Overview
- **Three Role-Based Portals:**
  - **Student:** Enroll, take 5-question adaptive quizzes, view instant explanations, BKT mastery graphs, and recommendations.
  - **Teacher:** Manage courses/topics/MCQs (3 courses, 9 topics, 135 MCQs), inspect cohort heatmap, view support indicators, run OULAD ML demo.
  - **Admin:** Monitor user accounts, toggle active status, inspect SQLite/API health.
- **Visual:** `docs/screenshots/01_landing_page.png`
- **Speaker Notes:** Briefly walk through the three user roles and show the clean landing page UI.

---

## Slide 6: System Architecture
- **Same-Origin Monolith:** Single **FastAPI** server serves both `/api/*` REST endpoints and static HTML5/CSS3/Vanilla JS pages.
- **Offline Assets:** `Chart.js v4.4.6` and `Lucide v0.460.0` bundled locally in `frontend/assets/vendor/`.
- **Persistence & ML:** SQLite (`adaptive_learning.db`, 9 tables) + Scikit-learn Joblib artifact (`oulad_risk_model.joblib`).
- **Visual:** `docs/diagrams/01_system_architecture.png`
- **Speaker Notes:** Explain why serving static frontend and API from the same origin avoids CORS complexity and keeps local Windows execution effortless.

---

## Slide 7: Technology Stack & Database Design
- **Frontend:** HTML5, CSS3, Vanilla JS (ES Modules), Fetch API, local Chart.js & Lucide.
- **Backend & Security:** Python 3.14, FastAPI, SQLAlchemy ORM, `bcrypt`, `HttpOnly` JWT cookies, double-submit CSRF.
- **Database (9 Normalised SQLite Tables, `PRAGMA foreign_keys=ON`):**
  `users`, `courses`, `topics`, `enrollments`, `questions`, `question_options`, `quiz_sessions`, `attempts`, `student_mastery`.
- **Visual:** `docs/diagrams/03_er_diagram.png`
- **Speaker Notes:** Note the practical deviations from the initial synopsis (Vanilla JS instead of React, SQLite instead of PostgreSQL, Docker deferred) and explain how SQLAlchemy keeps future PostgreSQL migration trivial.

---

## Slide 8: Bayesian Knowledge Tracing (BKT)
- **4 Prototype Parameters:** $P(L_0)=0.20$ (Prior), $P(T)=0.10$ (Learn), $P(G)=0.20$ (Guess), $P(S)=0.10$ (Slip).
- **Two-Step Update After Every Answer:**
  1. Compute Bayesian posterior given Correct or Incorrect observation.
  2. Apply learning transition: $P(L_t) = \text{posterior} + (1 - \text{posterior}) \cdot T$.
- **Adaptive Difficulty Thresholds:** `< 0.40` → **Easy** | `0.40–0.74` → **Medium** | `>= 0.75` → **Hard**.
- **Visual:** `docs/diagrams/07_bkt_workflow.png`
- **Speaker Notes:** Walk through one concrete number: starting at `20%`, a single correct answer raises mastery to `57.65%`, automatically stepping difficulty up from Easy to Medium.

---

## Slide 9: Adaptive Learning Demonstration (Verified Sequences)
- **Scenario A (Strong `5/5`):** `0.2000 → 0.5765 → 0.8737 → 0.9720 → 0.9943 → 0.9988` (`easy → medium → hard → hard → hard`)
- **Scenario B (Struggling `0/5`):** `0.2000 → 0.1273 → 0.1161 → 0.1145 → 0.1143 → 0.1143` (stays `easy`, flagged Weak)
- **Scenario C (Mixed `F,F,T,T,T`):** `0.2000 → 0.1273 → 0.1161 → 0.4344 → 0.7980 → 0.9521` (recovers `easy → medium → hard`)
- **Visuals:** `docs/screenshots/06_bkt_mastery_update.png` & `docs/screenshots/07_quiz_results.png`
- **Speaker Notes:** Emphasize that all three sequences were executed through the live quiz engine API—not hardcoded—and that `is_correct` is never sent to the browser before submission.

---

## Slide 10: OULAD Machine Learning Methodology
- **Dataset:** Public OULAD (`32,593` raw rows → `26,353` usable after excluding `6,232` early withdrawals `<= Day 60`).
- **Leakage Prevention:**
  - Strictly Day-60 features (`total_vle_clicks_60d`, `active_vle_days_60d`, `avg_assessment_score_60d`, etc.).
  - `GroupShuffleSplit` (`80/20`, `21,064` train / `5,289` test) grouped by `id_student`.
  - `SimpleImputer(median)` + `StandardScaler` fit strictly inside training folds.
- **Model Selection:** 5-fold `GroupKFold` CV (`0.8128` Random Forest vs `0.7966` Logistic Regression).
- **Visual:** `docs/diagrams/08_ml_training_pipeline.png`
- **Speaker Notes:** Highlight why Day-60 cutoffs and student-grouped splits are essential for honest early warning prediction.

---

## Slide 11: ML & BKT Evaluation Results
| Benchmark / Model | Key Verified Metrics |
| :--- | :--- |
| **OULAD Random Forest (Test `n=5,289`)** | **Acc:** `73.87%` · **Prec:** `73.54%` · **Rec:** `58.57%` · **F1:** `0.6521` · **ROC-AUC:** `0.7956` |
| **OULAD Logistic Regression (Test `n=5,289`)** | **Acc:** `71.58%` · **Prec:** `73.05%` · **Rec:** `50.75%` · **F1:** `0.5989` · **ROC-AUC:** `0.7763` |
| **ASSISTments BKT (`251,405` interactions)** | **ROC-AUC:** `0.6783` *(below `0.75` target — fixed params)* · **Brier:** `0.2226` |
- **Visuals:** `ml/results/roc_curve.png` & `ml/results/feature_importance.png`
- **Speaker Notes:** State metrics accurately, explain why `avg_assessment_score_60d` and `assessments_missed_due_60d` dominate feature importance, and openly note BKT's `0.6783` AUC limitation.

---

## Slide 12: Student & Teacher Dashboards
- **Student Dashboard:** Overall BKT mastery (attempted topics only), answer accuracy, weak/strong breakdown, personalised recommendation CTA.
- **Teacher Dashboard & Risk Alerts:**
  - Colour-coded Student–Topic Mastery Heatmap (`<40%` Red, `40–74%` Amber, `>=75%` Green).
  - **Strict Separation:** Rule-based live support indicators vs. OULAD Random Forest held-out demonstration.
- **Visuals:** `docs/screenshots/08_teacher_dashboard_heatmap.png` & `docs/screenshots/09_teacher_risk_prediction.png`
- **Speaker Notes:** Explain that live platform students are evaluated with transparent mastery rules rather than feeding incompatible quiz stats into the OULAD model.

---

## Slide 13: Testing, Security & Offline Verification
- **Automated Suite:** **`25/25` Pytest tests passed** (`0` failed, `1` harmless third-party `StarletteDeprecationWarning`).
- **26 Audit Test Cases:** Auth, RBAC (`403`), cross-owner isolation, duplicate-answer blocking (`409`), CSRF (`403`), deactivated account rejection (`401`/`403`).
- **Responsiveness & Offline Check:** `11/11` pages passed `375x812` mobile overflow check; Chrome verified with `--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1` (`0` external requests, `0` console errors).
- **Speaker Notes:** Mention that `setup.bat` and `start.bat` enable one-click offline demonstration on any Windows PC.

---

## Slide 14: Limitations & Future Scope
- **Honest Limitations:**
  - React → Vanilla JS; PostgreSQL → SQLite; Docker deferred.
  - Fixed BKT defaults give ASSISTments `ROC-AUC = 0.6783 < 0.75` target.
  - OULAD model is not directly applicable to live platform students.
  - Uncalibrated Random Forest probabilities & illustrative thresholds.
- **Future Scope:** Per-skill BKT parameter fitting (EM/pyBKT), longitudinal platform engagement logging for native risk retraining, PostgreSQL + HTTPS deployment.
- **Speaker Notes:** Transparency builds academic credibility—own every deviation and explain the practical engineering reasons clearly.

---

## Slide 15: Conclusion & Live Demonstration
- **Summary:** Working, tested, offline-ready CAP205 prototype uniting **BKT adaptive quizzing**, **teacher analytics**, and **leakage-safe OULAD risk prediction**.
- **Live Demo Flow (`start.bat` → `http://127.0.0.1:8000/`):**
  1. Landing & About (`/about.html`)
  2. Student (`student@als.test`): Fresh topic adaptive quiz (`20% → 58% → 87%`) + Chart.js results
  3. Teacher (`teacher@als.test`): Heatmap, Live Support, OULAD High/Low risk demo
  4. Admin (`admin@als.test`): User management & SQLite health
- **Speaker Notes:** Invite the panel to watch the 5–7 minute live walkthrough (or switch to `docs/screenshots/` backup if needed).

