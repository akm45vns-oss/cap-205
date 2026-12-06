# Database Schema — Adaptive Learning System (Implemented SQLite Schema)

The prototype uses **SQLite** (`adaptive_learning.db` in the project root) via SQLAlchemy ORM with `PRAGMA foreign_keys=ON` enabled on every database connection (`backend/app/database.py`). All **9 relational tables** below are actively created and used in Phases 2–7.

## Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ courses : "teaches"
    users ||--o{ enrollments : "enrolls"
    courses ||--o{ enrollments : "has"
    courses ||--o{ topics : "contains"
    topics ||--o{ questions : "has"
    questions ||--o{ question_options : "offers"
    users ||--o{ quiz_sessions : "takes"
    topics ||--o{ quiz_sessions : "covers"
    quiz_sessions ||--o{ attempts : "records"
    questions ||--o{ attempts : "answered_in"
    question_options ||--o{ attempts : "selected_in"
    users ||--o{ student_mastery : "tracks"
    topics ||--o{ student_mastery : "measured_for"
```

## Implemented Tables (9 Core Tables)

1. **`users`** (`backend/app/models/user.py`)
   - `id` (PK, Integer), `full_name` (String(120), NOT NULL), `email` (String(255), UNIQUE, NOT NULL), `password_hash` (String(255), NOT NULL), `role` (`student` | `teacher` | `admin`, NOT NULL), `is_active` (Boolean, DEFAULT TRUE), `created_at` (DateTime UTC).
2. **`courses`** (`backend/app/models/course.py`)
   - `id` (PK), `title` (String(150), NOT NULL), `description` (Text, nullable), `teacher_id` (FK -> `users.id`, ON DELETE CASCADE), `created_at` (DateTime UTC).
3. **`topics`** (`backend/app/models/course.py`)
   - `id` (PK), `course_id` (FK -> `courses.id`, ON DELETE CASCADE), `title` (String(150), NOT NULL), `description` (Text, nullable).
   - Unique constraint: `uq_course_topic_title(course_id, title)`.
4. **`enrollments`** (`backend/app/models/course.py`)
   - `id` (PK), `student_id` (FK -> `users.id`, ON DELETE CASCADE), `course_id` (FK -> `courses.id`, ON DELETE CASCADE), `enrolled_at` (DateTime UTC).
   - Unique constraint: `uq_student_course_enrollment(student_id, course_id)`.
5. **`questions`** (`backend/app/models/quiz.py`)
   - `id` (PK), `topic_id` (FK -> `topics.id`, ON DELETE CASCADE), `question_text` (Text, NOT NULL), `difficulty` (`easy` | `medium` | `hard`, indexed), `explanation` (Text, NOT NULL), `created_at` (DateTime UTC).
6. **`question_options`** (`backend/app/models/quiz.py`)
   - `id` (PK), `question_id` (FK -> `questions.id`, ON DELETE CASCADE), `option_text` (Text, NOT NULL), `is_correct` (Boolean, NOT NULL — excluded from student pre-submission schemas).
7. **`quiz_sessions`** (`backend/app/models/quiz.py`)
   - `id` (PK), `student_id` (FK -> `users.id`, ON DELETE CASCADE), `topic_id` (FK -> `topics.id`, ON DELETE CASCADE), `assigned_question_ids` (Text JSON array of assigned question IDs), `started_at` (DateTime UTC), `completed_at` (DateTime UTC, nullable), `status` (`in_progress` | `completed`).
8. **`attempts`** (`backend/app/models/quiz.py`)
   - `id` (PK), `quiz_session_id` (FK -> `quiz_sessions.id`, ON DELETE CASCADE), `student_id` (FK -> `users.id`, ON DELETE CASCADE), `question_id` (FK -> `questions.id`, ON DELETE RESTRICT), `selected_option_id` (FK -> `question_options.id`, ON DELETE RESTRICT), `is_correct` (Boolean, NOT NULL), `response_time_seconds` (Integer), `mastery_before` (Float, nullable), `mastery_after` (Float, nullable), `difficulty_at_attempt` (String(20), nullable), `attempted_at` (DateTime UTC).
   - Unique constraint: `uq_session_question_attempt(quiz_session_id, question_id)` prevents duplicate submissions from updating BKT mastery twice.
9. **`student_mastery`** (`backend/app/models/quiz.py`)
   - `id` (PK), `student_id` (FK -> `users.id`, ON DELETE CASCADE), `topic_id` (FK -> `topics.id`, ON DELETE CASCADE), `mastery_probability` (Float, DEFAULT 0.20), `total_attempts` (Integer, DEFAULT 0), `correct_attempts` (Integer, DEFAULT 0), `updated_at` (DateTime UTC).
   - Unique constraint: `uq_student_topic_mastery(student_id, topic_id)`.

> **Note on ML Evaluation & Risk Predictions:** Trained model artifacts (`ml/artifacts/oulad_risk_model.joblib`) and evaluation summaries (`ml/results/*.json`) are stored as local files rather than database tables. OULAD academic risk predictions run on demand in memory (`backend/app/ml/risk_predictor.py`), while live student learning support indicators are calculated dynamically from `student_mastery` and `attempts`.
