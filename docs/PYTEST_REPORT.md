# Full Pytest report

**PASS · 47 passed, 1 warning in 57.56s**

All 47 cases across 9 test modules passed. The run included 34 existing cases and the 13 new cases in [test_seed_from_syllabus.py](../backend/tests/test_seed_from_syllabus.py). No failures, collection errors, skips, expected failures or unexpected passes were reported. Pytest exited with code `0`.

| Run detail | Observed value |
|---|---|
| Start time (UTC) | 2026-12-20 17:55:32 |
| Source | `main` at `2623c61170c87dcc0bb088610cdd2aca17dbbd4b` plus the local seeder test file |
| Test configuration | [backend/pytest.ini](../backend/pytest.ini) with full discovery from the project root |
| Runtime | Windows, Python 3.14.4, Pytest 9.2.0, pluggy 1.7.0, AnyIO 4.16.0 |
| Web and auth | FastAPI 0.165.0, Starlette 1.10.0, HTTPX 0.29.0, Pydantic 2.14.4, bcrypt 5.0.0 |
| Data and research | SQLite 3.50.4, SQLAlchemy 2.1.9, pypdf 7.4.2, scikit-learn 1.9.1, joblib 1.6.0 |
| Isolation | `APP_ENV=test`, temporary SQLite file for application startup and health, separate fixture databases for request tests |
| Pass rate | 47 of 47 (100% of collected cases) |

## Results by module

| Module | Cases | Passed | Failed | Case time (s) |
|---|---:|---:|---:|---:|
| [test_auth.py](../backend/tests/test_auth.py) | 6 | 6 | 0 | 8.724 |
| [test_bkt_and_adaptive.py](../backend/tests/test_bkt_and_adaptive.py) | 4 | 4 | 0 | 6.449 |
| [test_classrooms_and_assessments.py](../backend/tests/test_classrooms_and_assessments.py) | 2 | 2 | 0 | 7.492 |
| [test_courses_and_quiz.py](../backend/tests/test_courses_and_quiz.py) | 3 | 3 | 0 | 10.761 |
| [test_health.py](../backend/tests/test_health.py) | 8 | 8 | 0 | 3.330 |
| [test_oulad_and_risk.py](../backend/tests/test_oulad_and_risk.py) | 5 | 5 | 0 | 5.148 |
| [test_practice_catalog.py](../backend/tests/test_practice_catalog.py) | 4 | 4 | 0 | 4.680 |
| [test_seed.py](../backend/tests/test_seed.py) | 2 | 2 | 0 | 4.647 |
| [test_seed_from_syllabus.py](../backend/tests/test_seed_from_syllabus.py) | 13 | 13 | 0 | 0.018 |
| **Total** | **47** | **47** | **0** | **51.249** |

The module times sum Pytest's JUnit case durations, including setup and teardown, rounded to milliseconds. The console elapsed time includes collection and other session overhead. The slowest case was the full classroom join, approval, question-set and grading lifecycle at 5.893 seconds.

## Syllabus validation change

The [saved test](../backend/tests/test_seed_from_syllabus.py#L83) calls `validate_questions(raw_items, expected_min=3)`. The [validator](../scripts/seed_from_syllabus.py#L657) accepts a minimum valid count. It returns an empty list when fewer than that many questions survive. The former keyword `target_count` was unsupported. The new test preserves the expected three valid entries and the difficulty set `{"easy", "medium", "hard"}`.

The other twelve cases exercise course-code removal, Arabic and Roman numerals, difficulty labels, PostgreSQL URL normalization and parsing numeric, compound and millisecond durations. The final case supplies a repeated stem, a boolean index, repeated options and an unknown difficulty. Its assertions check the resulting count and difficulty set. They do not separately check each retained stem or the awarded marks.

## Warning

One warning arose while importing `fastapi/testclient.py` at line 1.

```text
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

The existing filter in [backend/pytest.ini](../backend/pytest.ini#L3) targets a specific `DeprecationWarning` message. This run still emitted a `StarletteDeprecationWarning`. No dependency or warning filter was changed. Review the test client's HTTP transport when updating the web stack.

## Complete case log

Each row is one collected case, in execution order. Source links point to the relevant function definition, shared by its parameterized cases.

### Registration, login, logout, roles and persistence

`backend/tests/test_auth.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 1 | `test_student_registration_success` | [9](../backend/tests/test_auth.py#L9) | Pass | 1.462 |
| 2 | `test_duplicate_email_rejected` | [29](../backend/tests/test_auth.py#L29) | Pass | 0.951 |
| 3 | `test_login_success_and_wrong_password_rejected` | [43](../backend/tests/test_auth.py#L43) | Pass | 2.012 |
| 4 | `test_protected_me_and_logout` | [69](../backend/tests/test_auth.py#L69) | Pass | 1.092 |
| 5 | `test_role_based_access_control` | [94](../backend/tests/test_auth.py#L94) | Pass | 2.208 |
| 6 | `test_user_data_persists_across_sessions` | [137](../backend/tests/test_auth.py#L137) | Pass | 0.999 |

### Knowledge tracing, adaptive selection and teacher isolation

`backend/tests/test_bkt_and_adaptive.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 7 | `test_bkt_formula_correct_and_incorrect_exact_values` | [57](../backend/tests/test_bkt_and_adaptive.py#L57) | Pass | 0.003 |
| 8 | `test_bkt_valid_probability_range_and_difficulty_thresholds` | [75](../backend/tests/test_bkt_and_adaptive.py#L75) | Pass | 0.001 |
| 9 | `test_dynamic_adaptive_selection_fallback_and_persistence` | [90](../backend/tests/test_bkt_and_adaptive.py#L90) | Pass | 3.188 |
| 10 | `test_teacher_analytics_ownership_isolation` | [212](../backend/tests/test_bkt_and_adaptive.py#L212) | Pass | 3.257 |

### Classroom approval and assessment grading

`backend/tests/test_classrooms_and_assessments.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 11 | `test_teacher_and_student_registration_rbac` | [14](../backend/tests/test_classrooms_and_assessments.py#L14) | Pass | 1.599 |
| 12 | `test_classroom_join_approval_question_set_and_grading_lifecycle` | [41](../backend/tests/test_classrooms_and_assessments.py#L41) | Pass | 5.893 |

### Course authoring, ownership and quizzes

`backend/tests/test_courses_and_quiz.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 13 | `test_teacher_course_topic_question_lifecycle_and_validation` | [39](../backend/tests/test_courses_and_quiz.py#L39) | Pass | 1.826 |
| 14 | `test_role_and_ownership_restrictions` | [108](../backend/tests/test_courses_and_quiz.py#L108) | Pass | 3.858 |
| 15 | `test_enrollment_quiz_engine_and_security` | [143](../backend/tests/test_courses_and_quiz.py#L143) | Pass | 5.077 |

### Health, pages, assets, OpenAPI and configuration

`backend/tests/test_health.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 16 | `test_health_endpoint_returns_expected_structure` | [12](../backend/tests/test_health.py#L12) | Pass | 0.420 |
| 17 | `test_landing_page_served_successfully` | [24](../backend/tests/test_health.py#L24) | Pass | 0.635 |
| 18 | `test_about_page_served_successfully` | [32](../backend/tests/test_health.py#L32) | Pass | 0.483 |
| 19 | `test_static_css_and_js_accessible` | [40](../backend/tests/test_health.py#L40) | Pass | 0.466 |
| 20 | `test_model_summary_endpoint` | [57](../backend/tests/test_health.py#L57) | Pass | 0.533 |
| 21 | `test_swagger_docs_accessible` | [66](../backend/tests/test_health.py#L66) | Pass | 0.791 |
| 22 | `test_settings_load_sqlite_default` | [78](../backend/tests/test_health.py#L78) | Pass | 0.001 |
| 23 | `test_normalize_database_url_postgres_schemes` | [86](../backend/tests/test_health.py#L86) | Pass | 0.001 |

### OULAD inference, model loading and support indicators

`backend/tests/test_oulad_and_risk.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 24 | `test_oulad_feature_validation_and_missing_handling` | [50](../backend/tests/test_oulad_and_risk.py#L50) | Pass | 0.040 |
| 25 | `test_risk_category_thresholds` | [97](../backend/tests/test_oulad_and_risk.py#L97) | Pass | 0.001 |
| 26 | `test_model_loading_prediction_and_missing_artifact` | [107](../backend/tests/test_oulad_and_risk.py#L107) | Pass | 0.167 |
| 27 | `test_teacher_risk_endpoints_rbac_and_live_support_indicators` | [166](../backend/tests/test_oulad_and_risk.py#L166) | Pass | 3.319 |
| 28 | `test_bundled_oulad_artifact_prediction` | [252](../backend/tests/test_oulad_and_risk.py#L252) | Pass | 1.621 |

### Open practice, classroom scope and legacy migration

`backend/tests/test_practice_catalog.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 29 | `test_public_creation_and_managed_join_codes` | [41](../backend/tests/test_practice_catalog.py#L41) | Pass | 1.106 |
| 30 | `test_draft_questions_and_pending_assignments_are_locked` | [64](../backend/tests/test_practice_catalog.py#L64) | Pass | 1.208 |
| 31 | `test_one_set_in_three_contexts` | [98](../backend/tests/test_practice_catalog.py#L98) | Pass | 2.353 |
| 32 | `test_legacy_migration_is_idempotent_and_preserves_work` | [206](../backend/tests/test_practice_catalog.py#L206) | Pass | 0.013 |

### Development and production startup seeding

`backend/tests/test_seed.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 33 | `test_startup_seeding[production-0]` | [15](../backend/tests/test_seed.py#L15) | Pass | 1.972 |
| 34 | `test_startup_seeding[development-3]` | [15](../backend/tests/test_seed.py#L15) | Pass | 2.675 |

### Syllabus parsing helpers and MCQ validation

`backend/tests/test_seed_from_syllabus.py`

| # | Pytest case | Source line | Result | Seconds |
|---:|---|---:|---|---:|
| 35 | `test_strip_course_codes[CS101 Introduction to Computing-Introduction to Computing]` | [21](../backend/tests/test_seed_from_syllabus.py#L21) | Pass | 0.002 |
| 36 | `test_strip_course_codes[MATH-204A Linear Algebra-Linear Algebra]` | [21](../backend/tests/test_seed_from_syllabus.py#L21) | Pass | 0.001 |
| 37 | `test_strip_course_codes[Plain Course Title-Plain Course Title]` | [21](../backend/tests/test_seed_from_syllabus.py#L21) | Pass | 0.002 |
| 38 | `test_roman_or_int[1-1]` | [33](../backend/tests/test_seed_from_syllabus.py#L33) | Pass | 0.002 |
| 39 | `test_roman_or_int[IV-4]` | [33](../backend/tests/test_seed_from_syllabus.py#L33) | Pass | 0.001 |
| 40 | `test_roman_or_int[ix-9]` | [33](../backend/tests/test_seed_from_syllabus.py#L33) | Pass | 0.001 |
| 41 | `test_normalize_difficulty_level[Beginner-Easy]` | [46](../backend/tests/test_seed_from_syllabus.py#L46) | Pass | 0.001 |
| 42 | `test_normalize_difficulty_level[foundation-Easy]` | [46](../backend/tests/test_seed_from_syllabus.py#L46) | Pass | 0.001 |
| 43 | `test_normalize_difficulty_level[Expert Level-Advanced]` | [46](../backend/tests/test_seed_from_syllabus.py#L46) | Pass | 0.001 |
| 44 | `test_normalize_difficulty_level[anything else-Intermediate]` | [46](../backend/tests/test_seed_from_syllabus.py#L46) | Pass | 0.002 |
| 45 | `test_normalize_pg_url` | [50](../backend/tests/test_seed_from_syllabus.py#L50) | Pass | 0.001 |
| 46 | `test_parse_duration_seconds` | [55](../backend/tests/test_seed_from_syllabus.py#L55) | Pass | 0.002 |
| 47 | `test_validate_questions_filters_invalid_and_deduplicates` | [61](../backend/tests/test_seed_from_syllabus.py#L61) | Pass | 0.001 |

## Scope and reproduction

The suite used local FastAPI TestClient requests, SQLite and the bundled OULAD model. It did not exercise a live Render deployment, Supabase, real Groq requests, browser interactions or the GitHub Actions job. The pass rate measures executed tests. Code coverage was not measured. Since `DATABASE_URL` explicitly pointed at a temporary SQLite file named `adaptive_learning.db`, the settings check verified the resolved SQLite path and filename in that environment. The run did not separately test resolution with the variable absent.

For a fresh virtual environment, install [backend/requirements.txt](../backend/requirements.txt) and [scripts/requirements-seeder.txt](../scripts/requirements-seeder.txt). The latter declares `pypdf`, which the new test module imports through the seeder.

The following PowerShell commands reproduce the run from the project root in a new development shell. The temporary directory path is unique to each run. This example leaves the JUnit file and test database there for inspection.

```powershell
$testDirectory = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))
$env:PYTHONPATH = "backend"
$env:APP_ENV = "test"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:DATABASE_URL = "sqlite:///" + (Join-Path $testDirectory.FullName "adaptive_learning.db").Replace('\', '/')
$xmlPath = Join-Path $testDirectory.FullName "pytest-results.xml"
.\.venv\Scripts\python.exe -m pytest -c backend\pytest.ini -v -ra --tb=short --color=no --junitxml $xmlPath
```
