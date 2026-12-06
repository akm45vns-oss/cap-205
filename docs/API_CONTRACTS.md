# REST API Contracts — Adaptive Learning System

All protected routes verify the `HttpOnly` `access_token` JWT cookie; state-changing authenticated routes (`POST`, `PUT`, `PATCH`, `DELETE`) also require a matching `X-CSRF-Token` header against the `csrf_token` cookie.

## System & Transparency
- `GET /api/health` — Backend & SQLite connectivity check (`status`, `api_status`, `environment`, `timestamp`, `database`)
- `GET /api/model-summary` — Saved OULAD & BKT offline evaluation JSON summaries (used by `about.html`)

## Authentication (`/api/auth/*`)
- `POST /api/auth/register` — Public student registration (server-enforced `role="student"`, sets auth & CSRF cookies)
- `POST /api/auth/login` — Email/password login (`bcrypt`), checks `is_active`, sets `HttpOnly` JWT + CSRF cookies
- `POST /api/auth/logout` — CSRF-checked logout (clears cookies)
- `GET /api/auth/me` — Current authenticated user profile (`UserOut`, never returns `password_hash`)

## Administrator (`/api/admin/*`, `role="admin"`)
- `GET /api/admin/users` — Platform summary counts (`total_users`, `student_count`, `teacher_count`, `admin_count`, `total_courses`, `total_questions`) + user list
- `PATCH /api/admin/users/{user_id}/status` — Activate or deactivate a user account

## Teacher (`/api/teacher/*`, `role="teacher"`)
- `GET /api/teacher/courses`, `POST /api/teacher/courses` — List or create teacher-owned courses
- `GET /api/teacher/courses/{course_id}`, `PUT /api/teacher/courses/{course_id}` — Course detail & edit (ownership enforced)
- `POST /api/teacher/courses/{course_id}/topics`, `PUT /api/teacher/topics/{topic_id}` — Add or edit course topics
- `GET /api/teacher/questions`, `POST /api/teacher/questions`, `PUT /api/teacher/questions/{question_id}`, `DELETE /api/teacher/questions/{question_id}` — 4-option MCQ CRUD (1 correct option enforced)
- `GET /api/teacher/students` — Enrolled students & quiz attempt history across teacher's courses
- `GET /api/teacher/analytics` — Cohort mastery heatmap, topic summary, enrolled student count, and `< 40%` mastery support list
- `GET /api/teacher/risk-overview` — Live platform rule-based learning support indicators, OULAD evaluation summary, held-out examples, and ASSISTments BKT summary
- `POST /api/teacher/oulad-predict` — Validates 7 Day-60 OULAD features and returns `predict_proba()` score & risk category (`503` if artifact missing)

## Student (`/api/student/*`, `role="student"`)
- `GET /api/student/courses`, `POST /api/student/courses/{course_id}/enroll`, `GET /api/student/courses/{course_id}` — Browse, enroll idempotently, and view course topics
- `GET /api/student/history` — Completed and in-progress quiz session history
- `GET /api/student/progress` — BKT topic mastery, accuracy, weak/moderate/strong/unattempted buckets, and personalised recommendations

## Adaptive Quiz Engine (`/api/quizzes/*`, `role="student"`)
- `POST /api/quizzes/start` — Create quiz session & select initial question dynamically from current BKT mastery
- `GET /api/quizzes/{session_id}` — Fetch current question & BKT mastery (`is_correct` and `explanation` omitted)
- `POST /api/quizzes/{session_id}/answer` — Validate answer server-side, prevent duplicates (`409`), update `StudentMastery` + `Attempt`, and select next adaptive question
- `POST /api/quizzes/{session_id}/complete` — Mark session completed
- `GET /api/quizzes/{session_id}/results` — Score, mastery progression, difficulty progression, and per-question explanations
