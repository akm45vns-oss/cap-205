# ADAPTIVE LEARNING SYSTEM: AN AI-DRIVEN PLATFORM FOR PERSONALISED LEARNING THROUGH KNOWLEDGE TRACING AND LEARNER ANALYTICS

**Final Academic Project Report (CAP205 — Next Gen Computing Project I)**

---

## 1. Cover Page

- **Project Title:** Adaptive Learning System: An AI-Driven Platform for Personalised Learning through Knowledge Tracing and Learner Analytics
- **University:** Lovely Professional University
- **School:** School of Computer Applications
- **Programme:** Bachelor of Computer Applications (BCA)
- **Course:** CAP205 — Next Gen Computing Project I
- **Section / Group:** D1P2514 / Group 1
- **Submitted By:**
  - **Ayush Kumar Maurya** — Registration No. `12522247`
  - **Sujal Jaiswal** — Registration No. `12523811`
  - **Krishana Kumar Koushal** — Registration No. `12503786`
- **Faculty Mentor:** Dr. Ramandeep Kaur
- **Academic Session:** 2026

---

## 2. Student Declaration

We, **Ayush Kumar Maurya (12522247)**, **Sujal Jaiswal (12523811)**, and **Krishana Kumar Koushal (12503786)**, students of Bachelor of Computer Applications (Section D1P2514, Group 1) at the School of Computer Applications, Lovely Professional University, hereby declare that this academic project report titled *"Adaptive Learning System: An AI-Driven Platform for Personalised Learning through Knowledge Tracing and Learner Analytics"* describes the working software prototype developed under the guidance of **Dr. Ramandeep Kaur** for CAP205. All experimental metrics, test counts, and screenshots presented herein are derived directly from the implemented codebase, saved evaluation artifacts, and observed test executions.

---

## 3. Acknowledgement

We express our sincere gratitude to our faculty mentor, **Dr. Ramandeep Kaur**, for her continuous academic guidance, constructive feedback during design reviews, and encouragement to maintain technical rigor and honesty throughout the CAP205 project lifecycle. We also thank the School of Computer Applications, Lovely Professional University, for providing the curriculum framework and evaluation structure. Finally, we acknowledge the authors of the open-source libraries and public educational datasets (OULAD and ASSISTments 2009–2010) that enabled reproducible offline evaluation.

---

## 4. Abstract

Conventional e-learning platforms and Learning Management Systems (LMS) typically deliver identical static assessments to every student, offering raw percentage scores without estimating underlying concept mastery or dynamically adapting question difficulty. Furthermore, instructors often discover struggling learners only after summative failure occurs.

The **Adaptive Learning System** prototype addresses these limitations through a unified, offline-capable web application built with **FastAPI**, **SQLite** (via SQLAlchemy ORM), **HTML5 / CSS3 / Vanilla JavaScript**, locally bundled **Chart.js** and **Lucide Icons**, and **Scikit-learn**. The platform implements: (1) **Bayesian Knowledge Tracing (BKT)** to estimate student mastery probability at the individual topic level after every submitted answer ($P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$), (2) **per-question adaptive difficulty selection** (`easy`, `medium`, `hard`) with nearest-difficulty fallback and personalised topic recommendations, (3) **teacher learner analytics** featuring a colour-coded Student–Topic Mastery Heatmap and rule-based live learning support indicators, and (4) an **at-risk student prediction demonstration** powered by a Random Forest classifier trained on Day-60 records from the public Open University Learning Analytics Dataset (**OULAD**, $26,353$ usable records; held-out test `ROC-AUC = 0.7956`, `Accuracy = 73.87%`, `F1 = 0.6521`). Offline BKT validation across `251,405` interactions in **ASSISTments 2009–2010** yielded `ROC-AUC = 0.6783` and `Brier Score = 0.2226` using fixed prototype parameters. All `25` automated Pytest checks pass, security and role-based access controls are enforced server-side, and the prototype launches offline on Windows via one-click scripts.

---

## 5. Table of Contents

1. Cover Page
2. Student Declaration
3. Acknowledgement
4. Abstract
5. Table of Contents
6. Introduction
7. Background and Motivation
8. Problem Statement
9. Project Objectives
10. Literature Review
11. Existing-Solution Analysis
12. Research and Implementation Gap
13. Proposed System
14. Functional and Non-Functional Requirements
15. Technology Stack
16. System Architecture
17. System Design Diagrams
18. Database Design
19. Implementation Methodology
20. Bayesian Knowledge Tracing Algorithm
21. Adaptive Question-Selection Algorithm
22. OULAD Machine Learning Methodology
23. ASSISTments BKT Evaluation
24. Student, Teacher and Admin Modules
25. Actual Application Screenshots
26. Functional Testing
27. ML Evaluation Results
28. Results and Discussion
29. Limitations
30. Future Scope
31. Conclusion
32. References (IEEE Style)

---

## 6. Introduction

Digital learning environments have expanded rapidly across higher education, yet most classroom quiz portals remain one-size-fits-all. A beginner struggling with foundational Python syntax and an advanced student ready for edge-case debugging receive the exact same question sequence. Similarly, aggregate quiz marks conceal *which* specific concept a learner has mastered versus which one was answered through lucky guessing.

This project presents a working undergraduate prototype of an **Adaptive Learning System** tailored for Computer Applications education. Rather than acting as a static quiz bank, the system models each student's latent knowledge state per topic using **Bayesian Knowledge Tracing (BKT)**, adapts subsequent question difficulty in real time, visualizes mastery trajectories, equips teachers with cohort heatmaps and support indicators, and demonstrates supervised machine learning for early academic risk prediction on OULAD.

---

## 7. Background and Motivation

In undergraduate technical programmes such as BCA, foundational courses (Python Programming, Database Management Systems, and Machine Learning) build cumulatively. When a student fails to grasp early concepts like data types or SQL joins, subsequent topics compound the gap. Traditional LMS dashboards report only total marks after an assessment ends, forcing instructors to manually inspect individual answer sheets to diagnose weak concepts. Combining **probabilistic knowledge tracing** with **interpretable learner analytics** provides immediate guidance for students and early visibility for teachers.

---

## 8. Problem Statement

Static online quizzes and conventional LMS platforms suffer from four interrelated shortcomings:

1. **Lack of Topic-Level Mastery Estimation:** Raw quiz percentages treat a lucky guess and genuine conceptual mastery identically.
2. **Non-Adaptive Assessment:** All learners receive fixed difficulty questions, leading to frustration among beginners and boredom among high performers.
3. **Delayed Teacher Visibility:** Instructors lack real-time, concept-by-concept heatmaps showing where each student needs support.
4. **Absence of Early Academic Risk Screening:** Without early engagement and assessment analytics, academic risk is often recognized too late for timely mentoring.

---

## 9. Project Objectives

The primary objectives of the CAP205 prototype are:

- Estimate student mastery probability at the individual topic level using **Bayesian Knowledge Tracing**.
- Dynamically select each next practice question (`easy`, `medium`, `hard`) based on updated BKT mastery.
- Identify weak concepts (`< 40%` mastery) and generate prioritised personalised practice recommendations.
- Provide teacher analytics including cohort accuracy, Student–Topic Mastery Heatmaps, and rule-based live support indicators.
- Train and integrate a leakage-safe Machine Learning classifier on the public **OULAD** dataset (Day-60 cutoff) to demonstrate academic risk prediction.
- Evaluate BKT offline on **ASSISTments 2009–2010** and report actual metrics transparently.
- Support secure `student`, `teacher`, and `admin` roles with `bcrypt`, `HttpOnly` JWT cookies, CSRF protection, and server-side RBAC.
- Deliver an offline-ready, reproducible Windows demonstration package suitable for BCA viva.

---

## 10. Literature Review

1. **Corbett & Anderson (1994) — Bayesian Knowledge Tracing:** Introduced BKT as a two-state Hidden Markov Model (mastered vs. unmastered) parameterized by initial prior $P(L_0)$, learning transition $P(T)$, guess $P(G)$, and slip $P(S)$ [1]. BKT remains a cornerstone of Intelligent Tutoring Systems due to its mathematical interpretability and low computational cost.
2. **Feng, Heffernan & Koedinger (2009) — ASSISTments Platform:** Demonstrated how large-scale longitudinal skill-builder logs enable quantitative benchmarking of student knowledge models using ROC-AUC and prediction error metrics [2].
3. **Kuzilek, Hlosta & Zdrahal (2017) — Open University Learning Analytics Dataset (OULAD):** Published anonymised Virtual Learning Environment (VLE) clickstreams, demographics, and assessment submissions across 32,593 student-course records, establishing a standard benchmark for early dropout and failure prediction [3].
4. **Breiman (2001) — Random Forests:** Proposed ensemble bagging over decorrelated decision trees, offering strong tabular classification accuracy, robustness to non-linear feature interactions, and interpretable feature importance rankings [4].

---

## 11. Existing-Solution Analysis

| System / Platform | Adaptive Difficulty | Topic Mastery Tracing | Teacher Concept Heatmap | Early Risk ML | Local / Offline Academic Demo |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Moodle / Google Classroom** | Limited (manual branching) | No (raw scores only) | Partial | Plugin-dependent | Requires server/PHP/DB setup |
| **Commercial ITS (ALEKS / Knewton)** | Yes | Yes (proprietary) | Yes | Yes (cloud) | Closed-source, paid, internet-only |
| **CAP205 Prototype (Ours)** | **Yes (per-question BKT)** | **Yes (4-param BKT)** | **Yes (colour-coded)** | **Yes (OULAD RF Demo + Live Rules)** | **Yes (100% offline SQLite + FastAPI)** |

---

## 12. Research and Implementation Gap

Open-source educational tools rarely combine **real-time BKT adaptive quizzing**, **transparent teacher heatmaps**, and **leakage-safe early risk ML** inside a lightweight codebase understandable by undergraduate students. Conversely, academic papers often train risk models with **data leakage** (using end-of-semester features or ungrouped random splits where the same student appears in both train and test sets), or falsely feed incompatible quiz metrics into external VLE models. Our prototype explicitly closes this gap by enforcing strict Day-60 feature cutoffs, student-grouped splits, and an explicit architectural boundary between live platform support rules and the OULAD research demonstration.

---

## 13. Proposed System

The implemented **Adaptive Learning System** provides three dedicated role portals served from a single FastAPI backend:

- **Student Portal:** Course browsing & enrollment, topic mastery overview, 5-question adaptive quizzes (one question served at a time), instant backend grading with explanations and BKT delta feedback, Chart.js mastery progression graphs, quiz history, and prioritised recommendations.
- **Teacher Portal:** Course, topic, and 4-option MCQ bank management (seeded with 3 courses, 9 topics, and 135 MCQs), Student–Topic Mastery Heatmap, rule-based live learning support indicators, and an interactive OULAD Random Forest risk prediction & evaluation dashboard.
- **Administrator Portal:** Registered user directory, live platform summary counts, account activation/deactivation toggles, and database/API health monitoring.

---

## 14. Functional and Non-Functional Requirements

### Functional Requirements
- **FR-1:** Public landing, about/model-transparency, registration, and login pages.
- **FR-2:** Secure authentication with role-based redirects (`student`, `teacher`, `admin`) and server-forced `student` role on public registration.
- **FR-3:** Teacher CRUD for courses, topics, and 4-option MCQs (enforcing exactly 1 correct option).
- **FR-4:** Student enrollment, one-question-at-a-time adaptive quiz sessions, server-side grading, duplicate-submission prevention (`409`), and BKT mastery updates.
- **FR-5:** Personalised topic recommendations and Chart.js mastery progression charts.
- **FR-6:** Teacher mastery heatmap, live rule-based support indicators, and OULAD Joblib model inference (`POST /api/teacher/oulad-predict`).
- **FR-7:** Admin user status management and system health view.

### Non-Functional Requirements
- **NFR-1 (Offline Readiness):** Zero external CDN or internet API dependencies at runtime; `chart.umd.min.js` and `lucide.min.js` bundled locally.
- **NFR-2 (Security):** `bcrypt` password hashing, `HttpOnly` JWT cookies, double-submit `X-CSRF-Token` validation, pre-submission answer hiding, and server-side ownership checks.
- **NFR-3 (Responsiveness):** Clean desktop (`1280px`) and mobile (`375px`) rendering with zero horizontal overflow.
- **NFR-4 (Simplicity & Portability):** SQLite auto-initialization, idempotent seeding, and one-click Windows `.bat` startup without PostgreSQL, Docker, or Node.js.

---

## 15. Technology Stack

| Layer | Technologies Used | Purpose |
| :--- | :--- | :--- |
| **Frontend** | HTML5, CSS3, Vanilla JS (ES Modules), Fetch API | Lightweight multi-page UI without build complexity |
| **Bundled UI Libraries** | Chart.js `v4.4.6` (MIT), Lucide Icons `v0.460.0` (ISC) | Offline mastery graphs, bar charts, and crisp icons |
| **Backend API** | Python `3.14.4`, FastAPI, Uvicorn, Pydantic | Same-origin REST API and static asset server |
| **Database** | SQLite (`adaptive_learning.db`), SQLAlchemy ORM `2.0+` | 9 normalised tables with `PRAGMA foreign_keys=ON` |
| **Security** | `bcrypt`, `PyJWT` (`HS256`), double-submit CSRF | Password hashing, stateless auth cookies, RBAC |
| **Machine Learning** | Scikit-learn, NumPy, Pandas, Joblib, Matplotlib | BKT engine, OULAD Random Forest pipeline, plots |
| **Testing** | Pytest, FastAPI `TestClient`, Headless Chrome CDP | Automated unit/integration/UI/offline checks |

---

## 16. System Architecture

The application follows a **monolithic, same-origin web architecture** (`backend/app/main.py`). Serving both static HTML/CSS/JS files and `/api/*` endpoints from `http://127.0.0.1:8000` eliminates Cross-Origin Resource Sharing (CORS) cookie friction and keeps local deployment simple.

- **Routers (`backend/app/routers/`):** `auth.py`, `student.py`, `teacher.py`, `quiz.py`, `admin.py`.
- **Services (`backend/app/services/`):** `quiz_engine.py`, `recommendations.py`, `support_indicators.py`.
- **ML Modules (`backend/app/ml/`):** `bkt.py`, `risk_predictor.py`.
- **Static & ML Mounts:** `/css`, `/js`, `/assets`, `/student`, `/teacher`, `/admin`, and `/ml-results`.

---

## 17. System Design Diagrams

### 17.1 System Architecture Diagram
![System Architecture](diagrams/01_system_architecture.png)

### 17.2 Use Case Diagram
![Use Case Diagram](diagrams/02_use_case_diagram.png)

### 17.3 Entity-Relationship (ER) Diagram
![ER Diagram](diagrams/03_er_diagram.png)

### 17.4 Data Flow Diagram — Level 0 (Context Diagram)
![DFD Level 0](diagrams/04_dfd_level0.png)

### 17.5 Data Flow Diagram — Level 1
![DFD Level 1](diagrams/05_dfd_level1.png)

### 17.6 Adaptive Quiz Flowchart
![Adaptive Quiz Flowchart](diagrams/06_adaptive_quiz_flowchart.png)

### 17.7 Bayesian Knowledge Tracing Workflow
![BKT Workflow](diagrams/07_bkt_workflow.png)

### 17.8 Machine Learning Training Pipeline
![ML Training Pipeline](diagrams/08_ml_training_pipeline.png)

---

## 18. Database Design

All **9 tables** reside in `adaptive_learning.db` (SQLite) with `PRAGMA foreign_keys=ON` enforced on every connection (`backend/app/database.py`):

| # | Table Name | Primary Key | Key Columns & Constraints |
| :--- | :--- | :--- | :--- |
| 1 | `users` | `id` | `full_name`, `email` (UNIQUE), `password_hash`, `role` (`student`/`teacher`/`admin`), `is_active`, `created_at` |
| 2 | `courses` | `id` | `title`, `description`, `teacher_id` (FK -> `users.id`), `created_at` |
| 3 | `topics` | `id` | `course_id` (FK -> `courses.id`), `title`, `description`; `UQ(course_id, title)` |
| 4 | `enrollments` | `id` | `student_id` (FK -> `users.id`), `course_id` (FK -> `courses.id`), `enrolled_at`; `UQ(student_id, course_id)` |
| 5 | `questions` | `id` | `topic_id` (FK -> `topics.id`), `question_text`, `difficulty` (`easy`/`medium`/`hard`), `explanation`, `created_at` |
| 6 | `question_options` | `id` | `question_id` (FK -> `questions.id`), `option_text`, `is_correct` (never sent to students pre-submission) |
| 7 | `quiz_sessions` | `id` | `student_id` (FK), `topic_id` (FK), `assigned_question_ids` (JSON list), `started_at`, `completed_at`, `status` |
| 8 | `attempts` | `id` | `quiz_session_id` (FK), `student_id` (FK), `question_id` (FK), `selected_option_id` (FK), `is_correct`, `response_time_seconds`, `mastery_before`, `mastery_after`, `difficulty_at_attempt`, `attempted_at`; `UQ(quiz_session_id, question_id)` |
| 9 | `student_mastery` | `id` | `student_id` (FK), `topic_id` (FK), `mastery_probability` (default `0.20`), `total_attempts`, `correct_attempts`, `updated_at`; `UQ(student_id, topic_id)` |

---

## 19. Implementation Methodology

Development followed an incremental 7-phase engineering lifecycle:
1. **Phase 1 (Foundation):** Monorepo layout, FastAPI `/api/health`, landing/about UI.
2. **Phase 2 (Database & Auth):** SQLite + SQLAlchemy, `bcrypt`, `HttpOnly` JWT + CSRF, RBAC, seed script.
3. **Phase 3 (Courses & Quiz):** 3 courses, 9 topics, 135 MCQs, teacher/student portals, backend-graded quizzes.
4. **Phase 4 (BKT & Adaptation):** `bkt.py`, `student_mastery`, dynamic per-question selection, recommendations, heatmap, ASSISTments benchmark.
5. **Phase 5 (OULAD Risk ML):** Day-60 OULAD pipeline, Logistic Regression vs. Random Forest, Joblib inference, separation of OULAD demo vs. live support rules.
6. **Phase 6 (UI/UX Polish & Offline Bundling):** Local Chart.js & Lucide, responsive mobile fixes, `/api/model-summary`.
7. **Phase 7 (Audit & Packaging):** Full security/functional/offline audit, `setup.bat` & `start.bat`, `create_demo_db.py`, `docs/TESTING_REPORT.md`, `docs/DEMO_SCRIPT.md`, `docs/KNOWN_LIMITATIONS.md`, screenshots.

---

## 20. Bayesian Knowledge Tracing Algorithm

### 20.1 Model Parameters (`backend/app/ml/bkt.py`)
- **$P(L_0) = 0.20$** — Initial prior probability that a student already knows the topic.
- **$P(T) = 0.10$** — Probability of learning (transitioning from unmastered to mastered) after one practice opportunity.
- **$P(G) = 0.20$** — Probability an unmastered student guesses correctly.
- **$P(S) = 0.10$** — Probability a mastered student slips and answers incorrectly.

### 20.2 Mathematical Equations
Given current prior mastery $p = P(L_{t-1})$:
- **Posterior after a Correct answer:**
  $$\text{posterior} = \frac{p(1 - S)}{p(1 - S) + (1 - p)G}$$
- **Posterior after an Incorrect answer:**
  $$\text{posterior} = \frac{pS}{pS + (1 - p)(1 - G)}$$
- **Learning Transition:**
  $$P(L_t) = \text{posterior} + (1 - \text{posterior}) \cdot T$$
- **Predicted Next-Attempt Correctness:**
  $$P(\text{correct}) = P(L_t)(1 - S) + (1 - P(L_t))G$$

### 20.3 Worked Numerical Example (Starting at $p = 0.20$)
**Step 1 (Student answers Q1 Correctly):**
$$\text{posterior} = \frac{0.20 \times (1 - 0.10)}{0.20 \times 0.90 + (1 - 0.20) \times 0.20} = \frac{0.18}{0.18 + 0.16} = \frac{0.18}{0.34} \approx 0.529412$$
$$P(L_1) = 0.529412 + (1 - 0.529412) \times 0.10 = 0.529412 + 0.047059 = \mathbf{0.576471} \;(57.65\%)$$
Since $0.40 \le 0.5765 < 0.75$, the next question difficulty increases from **Easy** to **Medium**.

**Step 2 (Student answers Q1 Incorrectly instead):**
$$\text{posterior} = \frac{0.20 \times 0.10}{0.20 \times 0.10 + 0.80 \times (1 - 0.20)} = \frac{0.02}{0.02 + 0.64} = \frac{0.02}{0.66} \approx 0.030303$$
$$P(L_1) = 0.030303 + (1 - 0.030303) \times 0.10 = 0.030303 + 0.096970 = \mathbf{0.127273} \;(12.73\%)$$
Since $0.1273 < 0.40$, the next question remains **Easy**.

### 20.4 Verified Genuine Demonstration Sequences (Executed via Real Quiz Engine API)

| Scenario | Q1 | Q2 | Q3 | Q4 | Q5 | Difficulty Progression | Score |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **A: Strong (`[T,T,T,T,T]`)** | `0.2000→0.5765` | `0.5765→0.8737` | `0.8737→0.9720` | `0.9720→0.9943` | `0.9943→0.9988` | `easy→medium→hard→hard→hard` | `100%` |
| **B: Struggling (`[F,F,F,F,F]`)** | `0.2000→0.1273` | `0.1273→0.1161` | `0.1161→0.1145` | `0.1145→0.1143` | `0.1143→0.1143` | `easy→easy→easy→easy→easy` | `0%` |
| **C: Mixed (`[F,F,T,T,T]`)** | `0.2000→0.1273` | `0.1273→0.1161` | `0.1161→0.4344` | `0.4344→0.7980` | `0.7980→0.9521` | `easy→easy→easy→medium→hard` | `60%` |

---

## 21. Adaptive Question-Selection Algorithm

In `backend/app/services/quiz_engine.py`, each quiz session serves **up to 5 questions one at a time**:
1. `recommend_difficulty(mastery)` maps `< 0.40` → `easy`, `0.40–0.74` → `medium`, `>= 0.75` → `hard`.
2. Unattempted questions in the topic matching the target difficulty are sampled randomly (`DIFFICULTY_FALLBACK_ORDER` handles empty difficulty buckets by selecting the nearest available level: `easy → [easy, medium, hard]`, `medium → [medium, easy, hard]`, `hard → [hard, medium, easy]`).
3. After each answer, `QuizSession.assigned_question_ids` appends the next chosen question ID atomically inside the same SQLite transaction as `StudentMastery` and `Attempt`.
4. `backend/app/services/recommendations.py` ranks topics for student dashboards in 4 priority tiers: (1) weak attempted (`< 0.40`), (2) unattempted, (3) moderate (`0.40–0.74`), and (4) strong (`>= 0.75`).

---

## 22. OULAD Machine Learning Methodology

`ml/scripts/train_oulad.py` trains an academic outcome classifier on the public **Open University Learning Analytics Dataset (OULAD)** [3]:
- **Target Variable (`at_risk`):** `1` = `Fail` or `Withdrawn`, `0` = `Pass` or `Distinction` (`studentInfo.csv`).
- **Leakage-Safe Day-60 Cutoff:** Excludes `6,232` students with `date_unregistration <= 60` (from `32,593` raw rows → **`26,353` usable rows**, **`23,983` unique students**; `15,382` Not At-Risk, `10,971` At-Risk). All VLE clicks (`date <= 60`) and assessments (`date_submitted <= 60`) stop strictly at Day 60.
- **7 Engineered Features:** `total_vle_clicks_60d`, `active_vle_days_60d`, `avg_daily_clicks_60d`, `days_since_last_activity_60d` (`555` missing preserved as `NaN`), `assessments_submitted_60d`, `avg_assessment_score_60d` (`2,352` missing preserved as `NaN`), `assessments_missed_due_60d`.
- **Grouped Split & Pipeline Isolation:** `GroupShuffleSplit(test_size=0.20, random_state=42)` grouped by `id_student` produces `21,064` training rows and `5,289` held-out test rows. `SimpleImputer(strategy="median")` and `StandardScaler()` run inside Scikit-learn `Pipeline` objects fit strictly on training folds.
- **Model Selection:** 5-fold `GroupKFold` CV compared Logistic Regression (`CV ROC-AUC = 0.7966`) against Random Forest (`n_estimators=100, max_depth=10, min_samples_leaf=5, random_state=42`, `CV ROC-AUC = 0.8128`). Random Forest was selected and exported to `ml/artifacts/oulad_risk_model.joblib`.
- **Separation from Live Students:** Because live quiz-platform students lack VLE clickstream and module assignment features, `teacher/risk-alerts.html` separates the **OULAD ML Demonstration** from **Live Student Learning Support Indicators** (`support_indicators.py`, rule-based on `<40%` mastery, low accuracy, repeated errors, or `<3` attempts).

---

## 23. ASSISTments BKT Evaluation

`ml/scripts/evaluate_bkt.py` evaluated the fixed prototype BKT parameters ($P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$) without fitting on evaluation data across **`251,405` chronological interactions** (`4,151` unique students, `101` unique skills) from `assistments_2009_2010.csv` (`ml/results/bkt_assistments_evaluation.json`):
- **ROC-AUC:** `0.6783`
- **Brier Score:** `0.2226`

Because parameters are fixed heuristics rather than skill-fitted via Expectation-Maximization, `0.6783` is **below the original `0.75` synopsis target**. This limitation is openly reported on the About page, Risk Analytics page, and `KNOWN_LIMITATIONS.md`.

---

## 24. Student, Teacher and Admin Modules

- **Student Module (`frontend/student/*.html`, `js/student.js`, `js/quiz.js`):** Dashboard with BKT mastery summary and top recommendation; course catalog and topic readiness badges; adaptive quiz runner with progress bar, mastery badge, and feedback box; Chart.js results breakdown; quiz history table.
- **Teacher Module (`frontend/teacher/*.html`, `js/teacher.js`):** Dashboard with enrolled student count, cohort accuracy, and Student–Topic Mastery Heatmap (Red `<40%`, Amber `40–74%`, Green `>=75%`); course/topic/question CRUD pages; student attempt view; Risk & Support page with live support table, OULAD what-if predictor, and saved evaluation plots.
- **Admin Module (`frontend/admin/dashboard.html`, `js/admin.js`):** Platform counts (users, students, teachers, courses, questions), live SQLite/API health card, and user activation/deactivation table.

---

## 25. Actual Application Screenshots

### 25.1 Landing Page & Login Page
![Landing Page](screenshots/01_landing_page.png)
![Login Page](screenshots/02_login_page.png)

### 25.2 Student Dashboard & Course Topic View
![Student Dashboard](screenshots/03_student_dashboard.png)
![Student Course Page](screenshots/04_student_course.png)

### 25.3 Adaptive Quiz, BKT Mastery Update & Quiz Results
![Adaptive Quiz](screenshots/05_adaptive_quiz.png)
![BKT Mastery Update](screenshots/06_bkt_mastery_update.png)
![Quiz Results with Chart.js](screenshots/07_quiz_results.png)

### 25.4 Teacher Dashboard Heatmap, OULAD Risk Prediction & Evaluation Charts
![Teacher Dashboard Heatmap](screenshots/08_teacher_dashboard_heatmap.png)
![Teacher Risk Prediction](screenshots/09_teacher_risk_prediction.png)
![Model Evaluation Charts](screenshots/10_model_evaluation_charts.png)

### 25.5 Administrator Dashboard
![Admin Dashboard](screenshots/11_admin_dashboard.png)

---

## 26. Functional Testing

- **Automated Pytest Suite:** `$env:PYTHONPATH="backend"; .\.venv\Scripts\pytest.exe -c backend\pytest.ini backend\tests -v` → **`25 passed, 0 failed, 0 skipped, 1 warning`** (`StarletteDeprecationWarning` on `fastapi.testclient`, `24.29s`).
- **Manual / Audit Test Suite (`docs/TESTING_REPORT.md`):** `26` end-to-end test cases (`TC-01` to `TC-26`) verified public routes, registration role enforcement, CSRF/JWT/RBAC security, cross-owner isolation, duplicate submission `409` blocking, all 3 BKT scenarios, OULAD Low/Moderate/High predictions, `11/11` pages passing `375x812` mobile responsiveness with `0` console errors, and Chrome offline DNS-blocked verification (`--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1`).

---

## 27. ML Evaluation Results

### 27.1 OULAD Held-Out Test Set (`n = 5,289`, `ml/results/oulad_evaluation.json`)

| Model | 5-Fold CV ROC-AUC | Test Accuracy | Test Precision | Test Recall | Test F1-Score | Test ROC-AUC | Confusion Matrix `[[TN, FP], [FN, TP]]` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Logistic Regression** | `0.7966` | `0.7158` | `0.7305` | `0.5075` | `0.5989` | `0.7763` | `[[2664, 414], [1089, 1122]]` |
| **Random Forest (Selected)** | `0.8128` | `0.7387` | `0.7354` | `0.5857` | `0.6521` | `0.7956` | `[[2612, 466], [916, 1295]]` |

### 27.2 Confusion Matrix & ROC-AUC Verification Note
Direct arithmetic verification from the saved Random Forest confusion matrix (`TN=2612, FP=466, FN=916, TP=1295`, total `5,289`) confirms:
$$\text{Precision} = \frac{1295}{1295+466} = 0.7354, \quad \text{Recall} = \frac{1295}{1295+916} = 0.5857, \quad F_1 = \frac{2 \times 1295}{2 \times 1295 + 466 + 916} = \frac{2590}{3972} = 0.652064 \approx \mathbf{0.6521}$$
Thus the saved `0.6521` F1-score is mathematically exact (not `0.6504`). Running the saved `oulad_risk_model.joblib` directly against the `GroupShuffleSplit(random_state=42)` held-out split also independently confirmed `roc_auc_score = 0.7956`.

### 27.3 Generated ML Evaluation Plots
![Confusion Matrix](../../ml/results/confusion_matrix.png)
![ROC Curve](../../ml/results/roc_curve.png)
![Feature Importance](../../ml/results/feature_importance.png)

---

## 28. Results and Discussion

The prototype successfully integrates adaptive knowledge tracing, backend-secured quizzes, teacher analytics, and leakage-safe OULAD risk prediction inside a cohesive offline web application. Random Forest outperformed Logistic Regression on OULAD Day-60 prediction (`ROC-AUC 0.7956` vs `0.7763`) primarily because tree ensembles capture non-linear interactions between early VLE engagement (`avg_assessment_score_60d`, `assessments_missed_due_60d`, `days_since_last_activity_60d`) and withdrawal/failure. Meanwhile, moderate Random Forest recall (`58.57%`) reflects the inherent difficulty of predicting outcomes using only the first 60 days of activity before final exams.

---

## 29. Limitations

1. **Frontend Stack Deviation:** React was replaced by HTML5, CSS3, and Vanilla JavaScript to eliminate build tooling and enable 100% offline local asset bundling.
2. **Database Deviation:** PostgreSQL was replaced by SQLite (`adaptive_learning.db`) because PostgreSQL and Docker were unavailable on the development machine.
3. **Containerization Deferred:** Docker deployment (`Dockerfile`, `docker-compose.yml`) was deferred; Windows batch scripts (`setup.bat`, `start.bat`) handle local execution.
4. **BKT Benchmark Below Target:** Fixed BKT parameters achieved `ROC-AUC = 0.6783` on ASSISTments (`< 0.75` synopsis target) because per-skill parameter fitting was not implemented.
5. **OULAD vs. Live Platform Separation:** OULAD features do not exist for live quiz-only students, so live learners use transparent rule-based support indicators instead.
6. **Uncalibrated Probabilities & Small Question Bank:** Random Forest probabilities are uncalibrated, thresholds (`0.40`/`0.70`) are illustrative, and the sample bank contains 135 MCQs.

---

## 30. Future Scope

- Fit topic-specific BKT parameters $(L_0, T, G, S)$ via Expectation-Maximization or Deep Knowledge Tracing (DKT) once longitudinal classroom data is collected.
- Collect native VLE-style engagement logs within the platform so an at-risk classifier can be trained directly on live student cohorts.
- Migrate SQLAlchemy `DATABASE_URL` to PostgreSQL and containerize via Docker Compose for multi-user campus deployment over HTTPS (`COOKIE_SECURE=true`).
- Add automated CSV question import and teacher-configurable BKT thresholds.

---

## 31. Conclusion

This CAP205 project delivers a complete, verified, and academically honest **Adaptive Learning System** prototype. By combining **Bayesian Knowledge Tracing** for per-question adaptive assessment, **teacher heatmaps and rule-based support indicators**, and a **leakage-safe Random Forest classifier** trained on OULAD, the platform demonstrates how AI/ML techniques can personalise undergraduate learning while remaining transparent about data boundaries and model limitations.

---

## 32. References (IEEE Style)

[1] A. T. Corbett and J. R. Anderson, "Knowledge tracing: Modeling the acquisition of procedural knowledge," *User Modeling and User-Adapted Interaction*, vol. 4, no. 4, pp. 253–278, Dec. 1994.

[2] M. Feng, N. Heffernan, and K. Koedinger, "Addressing the assessment challenge with an online system that tutors as it assesses," *User Modeling and User-Adapted Interaction*, vol. 19, no. 3, pp. 243–266, Aug. 2009.

[3] J. Kuzilek, M. Hlosta, and Z. Zdrahal, "Open University Learning Analytics dataset," *Scientific Data*, vol. 4, Art. no. 170171, Nov. 2017.

[4] L. Breiman, "Random forests," *Machine Learning*, vol. 45, no. 1, pp. 5–32, Oct. 2001.

[5] F. Pedregosa et al., "Scikit-learn: Machine learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825–2830, 2011.

[6] S. Ramírez, "FastAPI documentation," FastAPI. Available: https://fastapi.tiangolo.com/

[7] M. Bayer, "SQLAlchemy: The Python SQL Toolkit and Object Relational Mapper." Available: https://www.sqlalchemy.org/

