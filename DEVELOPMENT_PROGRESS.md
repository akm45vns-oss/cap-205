# Development Progress Tracker

This document tracks actual, verified progress across all project phases. Items are marked completed only after implementation and verification.

| Phase | Name | Status | Notes |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Project foundation and architecture | Completed | Monorepo structure, landing/about pages, FastAPI `/api/health`, docs |
| **Phase 2** | Authentication, database and role management | Completed | SQLite (`adaptive_learning.db`), `users` table, bcrypt + JWT cookies, RBAC, login/register, role dashboards, admin user management, seed script, Pytest suite |
| **Phase 3** | Course, topic, question and quiz management | Completed | `courses`, `topics`, `enrollments`, `questions`, `question_options`, `quiz_sessions`, `attempts`; 3 seeded courses / 9 topics / 135 MCQs; Teacher & Student portals; quiz engine; Pytest suite |
| **Phase 4** | Bayesian Knowledge Tracing and adaptive recommendation engine | Completed | `bkt.py`, `student_mastery` table, safe SQLite migration, dynamic per-question adaptive selection, personalised recommendations, mastery charts, teacher heatmap, offline ASSISTments evaluation (`ROC-AUC=0.6783`, `Brier=0.2226`), Pytest suite |
| **Phase 5** | At-risk student machine learning pipeline | Completed | OULAD Day-60 preprocessing, Logistic Regression vs Random Forest (`ROC-AUC=0.7956`), Joblib model integration, `teacher/risk-alerts.html` separating OULAD ML demo from live platform support indicators, Pytest suite |
| **Phase 6** | Final UI/UX and dashboard improvements | Completed | Polished public pages, offline local Chart.js & Lucide assets, adaptive quiz & results UI, Student/Teacher/Admin dashboards, OULAD & BKT evaluation display, responsive layout, browser console & E2E walkthrough |
| **Phase 7** | Final prototype audit, testing & demonstration preparation | Completed | Full functional/security/offline audit, 3 BKT scenarios verified, confusion-matrix & ML verification, `setup.bat` & `start.bat`, `create_demo_db.py`, genuine screenshots in `docs/screenshots/`, `TESTING_REPORT.md`, `DEMO_SCRIPT.md`, `KNOWN_LIMITATIONS.md`, final documentation & Pytest verification |
| **Post-Code** | Academic report, presentation and viva | Ready | Technical prototype frozen; ready for CAP205 presentation and viva |
