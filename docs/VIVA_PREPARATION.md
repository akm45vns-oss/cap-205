# Viva Preparation Guide (50 Questions & Answers) — Adaptive Learning System

**Course:** CAP205 — Next Gen Computing Project I | **Programme:** BCA (Section D1P2514, Group 1)

---

## Section A: General Project & Problem Statement (Q1–Q6)

**Q1. What is the title and main goal of your project?**  
**A:** *Adaptive Learning System: An AI-Driven Platform for Personalised Learning through Knowledge Tracing and Learner Analytics.* It estimates each student's topic-level mastery using Bayesian Knowledge Tracing (BKT), adapts quiz difficulty question by question, recommends weak topics, and gives teachers heatmaps plus an OULAD Random Forest risk prediction demo.

**Q2. What real-world problem does this system solve?**  
**A:** Traditional LMS quizzes give every learner the exact same static questions and only show a final percentage score. They cannot distinguish lucky guessing from true mastery, adapt difficulty in real time, or highlight concept-level weaknesses early.

**Q3. Why is BKT considered an AI technique?**  
**A:** Bayesian Knowledge Tracing is a probabilistic graphical model (specifically a 2-state Hidden Markov Model) that performs Bayesian inference under uncertainty—updating a hidden cognitive state (*mastered* vs. *unmastered*) from noisy observable evidence (correct/incorrect answers subject to guessing and slipping).

**Q4. Who are the three user roles and what can each do?**  
**A:** **Student** (browse/enroll in courses, take adaptive quizzes, view BKT mastery graphs and recommendations), **Teacher** (manage courses/topics/4-option MCQs, view cohort BKT heatmap, live support indicators, and OULAD ML risk demo), and **Admin** (view platform counts, activate/deactivate users, monitor SQLite/API health).

**Q5. What did each team member contribute and how did AI-assisted development support the project?**  
**A:** *(State honestly based on your actual team split during viva—do not invent false claims.)* Our 3-member group (Ayush Kumar Maurya, Sujal Jaiswal, Krishana Kumar Koushal) divided responsibilities across requirements/synopsis design, frontend portal & UI verification, backend API/BKT logic, ML dataset pipelines, and documentation/testing, mentored by Dr. Ramandeep Kaur. AI-assisted coding tools accelerated boilerplate generation, debugging, and test scaffolding, while we reviewed, verified, and tested every equation, endpoint, and ML metric ourselves.

**Q6. What is the difference between live student support indicators and OULAD predictions?**  
**A:** Live platform students only have quiz attempts and BKT mastery, so they are evaluated with transparent **rule-based support indicators** (`<40%` mastery, low accuracy, `<3` attempts = Insufficient data). OULAD predictions use a **Random Forest** trained on Day-60 VLE clickstreams and module assignment deadlines, shown strictly as a research dataset demonstration.

---

## Section B: Frontend — HTML, CSS & Vanilla JavaScript (Q7–Q12)

**Q7. Why did you switch from React (in the synopsis) to HTML, CSS, and Vanilla JavaScript?**  
**A:** React requires Node.js build tools (`npm`, bundling, transpilation), which adds complexity for an undergraduate prototype. HTML5, CSS3, and Vanilla JS ES modules run directly from FastAPI with zero build step, are easy to explain line-by-line in viva, and work 100% offline.

**Q8. How does your frontend communicate with the FastAPI backend?**  
**A:** Through `frontend/js/api.js` using the browser's native `fetch()` API against same-origin `/api/*` routes, sending `credentials: "same-origin"` for cookies and attaching `X-CSRF-Token` on mutating requests.

**Q9. How does the application work completely offline without internet?**  
**A:** Both external libraries—`chart.umd.min.js` (Chart.js v4.4.6) and `lucide.min.js` (Lucide v0.460.0)—are downloaded and served locally from `frontend/assets/vendor/`. All CSS, JS, SQLite, Joblib models, and PNG plots reside locally. We verified this in headless Chrome by blocking all non-localhost DNS lookups.

**Q10. How did you ensure mobile responsiveness?**  
**A:** We used responsive CSS Grid (`repeat(auto-fit, minmax(190px, 1fr))`), media queries at `900px` and `768px` (`responsive.css`, `dashboard.css`), and `min-width: 0` on grid containers, verified at `375x812` in Chrome with zero horizontal overflow across all 11 tested pages.

**Q11. Why do you use `createElement` and `textContent` instead of `innerHTML` for dynamic data?**  
**A:** Using `textContent` prevents Cross-Site Scripting (XSS) if a teacher or student enters HTML/script characters in a course title, question text, or user name.

**Q12. What is Chart.js used for in the frontend?**  
**A:** It renders the student's per-question BKT mastery progression line chart on `student/results.html` and the Logistic Regression vs. Random Forest comparison bar chart on `teacher/risk-alerts.html`.

---

## Section C: Backend — Python, FastAPI, SQLite & SQLAlchemy (Q13–Q20)

**Q13. Why did you replace PostgreSQL with SQLite?**  
**A:** PostgreSQL and Docker were not installed on the target Windows demonstration machine. SQLite (`adaptive_learning.db`) is built into Python, requires zero external server setup, and uses SQLAlchemy ORM so switching back to PostgreSQL only requires changing `DATABASE_URL` in `.env`.

**Q14. How do you enforce foreign keys in SQLite?**  
**A:** SQLite ignores foreign-key constraints by default, so `backend/app/database.py` registers a SQLAlchemy `connect` event listener that executes `PRAGMA foreign_keys=ON;` on every connection.

**Q15. Why FastAPI instead of Flask or Django?**  
**A:** FastAPI provides automatic Pydantic request/response validation, clean dependency injection (`Depends(get_db)`, `Depends(require_role)`), high performance, and built-in Swagger documentation at `/docs`.

**Q16. How many tables are in your database and what are they?**  
**A:** **9 tables:** `users`, `courses`, `topics`, `enrollments`, `questions`, `question_options`, `quiz_sessions`, `attempts`, and `student_mastery`.

**Q17. What does `student_mastery` store and why is `(student_id, topic_id)` unique?**  
**A:** It stores `mastery_probability`, `total_attempts`, `correct_attempts`, and `updated_at`. The unique constraint guarantees one authoritative BKT mastery state per student per topic.

**Q18. How does `quiz_sessions.assigned_question_ids` work?**  
**A:** It stores a JSON array of question IDs assigned so far in that session. Because questions are selected dynamically one at a time after each answer, the array grows from 1 ID up to 5 IDs as the student progresses.

**Q19. What happens if a topic runs out of questions at the recommended difficulty?**  
**A:** `select_next_question()` in `quiz_engine.py` uses `DIFFICULTY_FALLBACK_ORDER` to select an unseen question from the nearest available difficulty (e.g., `medium` → `easy` → `hard`) and explains the fallback to the student.

**Q20. How are the 135 sample questions structured?**  
**A:** `app/seed_data.py` seeds 3 courses (*Python Programming*, *Database Management System*, *Machine Learning*), 3 topics per course (9 total), and 15 MCQs per topic (5 easy, 5 medium, 5 hard = 135 MCQs).

---

## Section D: Authentication & Security (Q21–Q26)

**Q21. How are user passwords stored?**  
**A:** Hashed with `bcrypt` using a per-user random salt (`hash_password()`). Plaintext passwords and `password_hash` are never returned in API responses (`UserOut`).

**Q22. Why do you store JWTs in `HttpOnly` cookies instead of `localStorage`?**  
**A:** `localStorage` is readable by any JavaScript running on the page (vulnerable to XSS). An `HttpOnly` cookie cannot be accessed via `document.cookie` in JavaScript.

**Q23. How do you protect against Cross-Site Request Forgery (CSRF)?**  
**A:** Using the double-submit cookie pattern: login sets a readable `csrf_token` cookie, and state-changing endpoints verify via `verify_csrf()` that the `X-CSRF-Token` header matches that cookie.

**Q24. Can someone create an admin account using the public registration API?**  
**A:** No. `POST /api/auth/register` ignores any client-supplied role and hardcodes `role="student"` on the server.

**Q25. How do you prevent students from seeing quiz answers in browser DevTools?**  
**A:** Active quiz endpoints serialize questions using `QuestionStudentOut` and `QuestionOptionStudentOut`, which omit `is_correct` and `explanation` until `POST /api/quizzes/{id}/answer` grades the submission on the backend.

**Q26. What stops a student from submitting the same question twice to inflate BKT mastery?**  
**A:** `attempts` has a `UniqueConstraint("quiz_session_id", "question_id")` and `quiz.py` explicitly checks for an existing attempt, returning HTTP `409 Conflict` without updating mastery again.

---

## Section E: Bayesian Knowledge Tracing & Adaptive Learning (Q27–Q33)

**Q27. What are the 4 parameters in your BKT model?**  
**A:** $P(L_0)=0.20$ (initial mastery), $P(T)=0.10$ (learning transition), $P(G)=0.20$ (guess), and $P(S)=0.10$ (slip).

**Q28. Is BKT mastery the same as quiz accuracy?**  
**A:** No. Quiz accuracy is simply `correct / total`. BKT mastery is a Bayesian probability that accounts for guessing, slipping, and learning over chronological attempts—so getting 3 correct after 2 early mistakes yields `95.21%` BKT mastery even though raw accuracy is `60%`.

**Q29. Walk through one BKT update calculation by hand.**  
**A:** Starting at $p=0.20$ with a **correct** answer:  
$\text{posterior} = \frac{0.20 \times (1-0.10)}{0.20 \times 0.90 + 0.80 \times 0.20} = \frac{0.18}{0.34} = 0.5294$.  
Applying learning transition: $P(L_1) = 0.5294 + (1 - 0.5294) \times 0.10 = \mathbf{0.5765}$ (`57.65%`).

**Q30. How does BKT mastery map to question difficulty?**  
**A:** `recommend_difficulty()` maps `< 0.40` → `easy`, `0.40–0.74` → `medium`, and `>= 0.75` → `hard`.

**Q31. Why doesn't mastery hit 0% after 5 wrong answers or 100% instantly?**  
**A:** Because $P(G)=0.20$ and $P(S)=0.10$ prevent certainty from a single observation, and $P(T)=0.10$ adds a 10% learning chance after every practice opportunity (so 5 wrong answers converge near `0.1143`).

**Q32. Why does the BKT model not achieve the original 0.75 ROC-AUC target on ASSISTments?**  
**A:** We used fixed global prototype parameters ($0.20, 0.10, 0.20, 0.10$) without fitting skill-specific parameters via Expectation-Maximization on the `251,405` ASSISTments interactions. Therefore it achieved `ROC-AUC = 0.6783` and `Brier = 0.2226`.

**Q33. How do personalised recommendations prioritise topics?**  
**A:** `recommendations.py` ranks: (1) attempted weak topics (`< 0.40`), (2) unattempted topics, (3) moderate topics (`0.40–0.74`), and (4) strong topics (`>= 0.75`).

---

## Section F: OULAD Machine Learning, Metrics & Leakage (Q34–Q44)

**Q34. What is OULAD and why did you use it?**  
**A:** The Open University Learning Analytics Dataset is a public benchmark containing `32,593` student-course records with VLE clickstreams and assessment submissions, ideal for training an early academic risk classifier.

**Q35. How is the binary target variable defined?**  
**A:** `1` = At-Risk (`Fail` or `Withdrawn`), `0` = Not At-Risk (`Pass` or `Distinction`).

**Q36. Why did you use a Day-60 cutoff and exclude early withdrawals?**  
**A:** Predicting academic risk *early* requires using only data available on or before Day 60. Students who already withdrew by Day 60 (`6,232` rows) are excluded because their outcome is already known, leaving `26,353` usable records.

**Q37. What is data leakage and how did you prevent it?**  
**A:** Data leakage occurs when future or test-set information leaks into training. We prevented it by: (1) filtering VLE clicks and assessments to `<= Day 60`, (2) using `GroupShuffleSplit` grouped by `id_student` so no student appears in both train (`21,064`) and test (`5,289`), and (3) fitting `SimpleImputer` and `StandardScaler` inside Scikit-learn `Pipeline`s strictly on training folds.

**Q38. Why did you preserve missing `avg_assessment_score_60d` as `NaN` instead of `0`?**  
**A:** Having no submitted assessment by Day 60 is different from scoring `0%`. Keeping `NaN` lets the pipeline's `SimpleImputer(strategy="median")` handle missingness cleanly inside training folds.

**Q39. Why did you choose Random Forest over Logistic Regression?**  
**A:** Random Forest achieved higher 5-fold grouped cross-validation ROC-AUC (`0.8128` vs. `0.7966`) and held-out test ROC-AUC (`0.7956` vs. `0.7763`) because decision-tree ensembles capture non-linear interactions between click activity and missed deadlines.

**Q40. What are the Random Forest held-out test metrics?**  
**A:** On `5,289` test records (`CM = [[2612, 466], [916, 1295]]`): **Accuracy** = `73.87%`, **Precision** = `73.54%`, **Recall** = `58.57%`, **F1-score** = `0.6521`, **ROC-AUC** = `0.7956`.

**Q41. Why is the Random Forest recall (`58.57%`) relatively moderate?**  
**A:** We only use early features from the first 60 days of a multi-month course. Many students who appear active at Day 60 face difficulties later in the semester, limiting how many future failures can be caught early without raising excessive false alarms.

**Q42. What is ROC-AUC and why does it matter more than Accuracy alone?**  
**A:** ROC-AUC measures how well predicted probabilities rank At-Risk students above Not At-Risk students across all decision thresholds (`0.5` = random, `1.0` = perfect), making it robust to class imbalance (`15,382` vs `10,971`).

**Q43. Can the OULAD model predict outcomes for students registered on your platform?**  
**A:** No. Our platform records quiz attempts and BKT mastery, not OULAD's Day-60 VLE clickstreams or module assignment deadlines. Feeding quiz metrics into OULAD features would be invalid, so live students use rule-based support indicators instead.

**Q44. How is the trained model used at runtime?**  
**A:** FastAPI loads `ml/artifacts/oulad_risk_model.joblib` once via `risk_predictor.py`, validates the 7 inputs, calls `pipeline.predict_proba(df)[0][1]`, and maps `<0.40` Low, `0.40–0.69` Moderate, `>=0.70` High.

---

## Section G: Testing, Limitations & Future Scope (Q45–Q50)

**Q45. How did you test the system?**  
**A:** With `25` automated Pytest tests (`backend/tests/`), `26` end-to-end functional/security/offline audit cases (`docs/TESTING_REPORT.md`), and headless Chrome CDP checks across `11` pages (`0` console errors, `0` failed requests, `375x812` mobile responsive).

**Q46. What happens if `oulad_risk_model.joblib` is deleted or missing?**  
**A:** The web app continues running normally; `predict_oulad_risk()` raises `ModelArtifactNotFoundError`, and `/api/teacher/oulad-predict` returns HTTP `503` with a clear message telling the user to run `ml/scripts/train_oulad.py`.

**Q47. How do you launch the project for demonstration?**  
**A:** Run `setup.bat` once on a new Windows machine, then double-click `start.bat` to verify `.venv`, start Uvicorn on `http://127.0.0.1:8000`, and open the browser automatically.

**Q48. Why was Docker deployment deferred?**  
**A:** Docker Desktop was not installed on the development machine. We kept `Dockerfile` and `docker-compose.yml` as reference templates and prioritized reliable one-click Windows `.bat` execution.

**Q49. What are the main limitations of this prototype?**  
**A:** Fixed BKT parameters (`0.6783` ASSISTments AUC < `0.75` target), OULAD model not applicable to live platform students, uncalibrated RF probabilities with illustrative cutoffs, 135-question sample bank, and SQLite/Vanilla JS simplifications.

**Q50. What is the future scope of this project?**  
**A:** Fitting per-topic BKT parameters via Expectation-Maximization, collecting native VLE engagement logs to train a platform-specific risk classifier, migrating to PostgreSQL with Docker Compose + HTTPS, and adding bulk CSV question import.

