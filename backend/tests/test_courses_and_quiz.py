"""
Phase 3 Course, Topic, Question Bank, Enrollment, and Quiz Engine Tests
(using isolated temporary SQLite database via conftest.py).
"""

from app.models.user import User
from app.utils.security import hash_password


def _seed_user(db_factory, full_name: str, email: str, password: str, role: str) -> User:
    with db_factory() as db:
        user = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _login(client, email: str, password: str) -> str:
    client.cookies.clear()
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return client.cookies.get("csrf_token")


def _valid_options(correct_idx: int = 0) -> list[dict]:
    return [
        {"option_text": f"Option {i + 1}", "is_correct": (i == correct_idx)}
        for i in range(4)
    ]


def test_teacher_course_topic_question_lifecycle_and_validation(client, test_db_session_factory):
    """Teacher can create course, topic, valid question; invalid options are rejected."""
    _seed_user(test_db_session_factory, "Teacher One", "t1@als.test", "Teach123", "teacher")
    csrf = _login(client, "t1@als.test", "Teach123")

    # Create course
    c_resp = client.post(
        "/api/teacher/courses",
        json={"title": "Python Basics", "description": "Intro Python"},
        headers={"X-CSRF-Token": csrf},
    )
    assert c_resp.status_code == 201
    course_id = c_resp.json()["id"]

    # Create topic
    t_resp = client.post(
        f"/api/teacher/courses/{course_id}/topics",
        json={"title": "Variables", "description": "Types"},
        headers={"X-CSRF-Token": csrf},
    )
    assert t_resp.status_code == 201
    topic_id = t_resp.json()["id"]

    # Invalid options: only 3 options
    bad_q1 = client.post(
        "/api/teacher/questions",
        json={
            "topic_id": topic_id,
            "question_text": "What is int?",
            "difficulty": "easy",
            "explanation": "Integer type",
            "options": _valid_options(0)[:3],
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert bad_q1.status_code == 422

    # Invalid options: 2 correct options
    bad_opts = _valid_options(0)
    bad_opts[1]["is_correct"] = True
    bad_q2 = client.post(
        "/api/teacher/questions",
        json={
            "topic_id": topic_id,
            "question_text": "What is int?",
            "difficulty": "easy",
            "explanation": "Integer type",
            "options": bad_opts,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert bad_q2.status_code == 422

    # Valid question
    good_q = client.post(
        "/api/teacher/questions",
        json={
            "topic_id": topic_id,
            "question_text": "Which keyword defines a function?",
            "difficulty": "easy",
            "explanation": "def defines functions in Python.",
            "options": _valid_options(2),
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert good_q.status_code == 201
    assert len(good_q.json()["options"]) == 4


def test_role_and_ownership_restrictions(client, test_db_session_factory):
    """Students cannot access teacher APIs; teachers cannot modify other teachers' courses."""
    _seed_user(test_db_session_factory, "Teacher A", "ta@als.test", "Pass123", "teacher")
    _seed_user(test_db_session_factory, "Teacher B", "tb@als.test", "Pass123", "teacher")
    _seed_user(test_db_session_factory, "Student S", "s1@als.test", "Pass123", "student")

    csrf_a = _login(client, "ta@als.test", "Pass123")
    c_resp = client.post(
        "/api/teacher/courses",
        json={"title": "Teacher A Course", "description": "Owned by A"},
        headers={"X-CSRF-Token": csrf_a},
    )
    course_id = c_resp.json()["id"]

    # Teacher B cannot edit Teacher A's course
    csrf_b = _login(client, "tb@als.test", "Pass123")
    forbidden_edit = client.put(
        f"/api/teacher/courses/{course_id}",
        json={"title": "Hacked", "description": "Nope"},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert forbidden_edit.status_code == 403

    # Student cannot access teacher endpoints
    csrf_s = _login(client, "s1@als.test", "Pass123")
    student_teacher_get = client.get("/api/teacher/courses")
    assert student_teacher_get.status_code == 403
    student_teacher_post = client.post(
        "/api/teacher/courses",
        json={"title": "Student Course"},
        headers={"X-CSRF-Token": csrf_s},
    )
    assert student_teacher_post.status_code == 403


def test_enrollment_quiz_engine_and_security(client, test_db_session_factory):
    """
    Tests enrollment, duplicate enrollment prevention, quiz start, unexposed answers,
    correct/incorrect evaluation, duplicate answer rejection, score calculation,
    and cross-student quiz isolation.
    """
    _seed_user(test_db_session_factory, "Teacher", "teach@als.test", "Pass123", "teacher")
    _seed_user(test_db_session_factory, "Student 1", "stu1@als.test", "Pass123", "student")
    _seed_user(test_db_session_factory, "Student 2", "stu2@als.test", "Pass123", "student")

    # Teacher sets up course, topic, and 2 questions (tests < 5 questions gracefully)
    csrf_t = _login(client, "teach@als.test", "Pass123")
    course_id = client.post(
        "/api/teacher/courses",
        json={"title": "DBMS", "description": "SQL"},
        headers={"X-CSRF-Token": csrf_t},
    ).json()["id"]
    topic_id = client.post(
        f"/api/teacher/courses/{course_id}/topics",
        json={"title": "SQL Basics", "description": "Select"},
        headers={"X-CSRF-Token": csrf_t},
    ).json()["id"]

    correct_option_by_q = {}
    wrong_option_by_q = {}
    for idx in range(2):
        q_resp = client.post(
            "/api/teacher/questions",
            json={
                "topic_id": topic_id,
                "question_text": f"Sample SQL Question {idx + 1}?",
                "difficulty": "easy",
                "explanation": f"Explanation {idx + 1}",
                "options": _valid_options(0),
            },
            headers={"X-CSRF-Token": csrf_t},
        ).json()
        q_id = q_resp["id"]
        correct_option_by_q[q_id] = next(o["id"] for o in q_resp["options"] if o["is_correct"])
        wrong_option_by_q[q_id] = next(o["id"] for o in q_resp["options"] if not o["is_correct"])

    # Student 1 requests enrollment; duplicate request prevented; locked until teacher approves
    csrf_s1 = _login(client, "stu1@als.test", "Pass123")
    enr1 = client.post(
        f"/api/student/courses/{course_id}/enroll",
        headers={"X-CSRF-Token": csrf_s1},
    )
    assert enr1.status_code == 201
    assert enr1.json()["status"] == "pending"
    enrollment_id = enr1.json()["id"]
    enr_dup = client.post(
        f"/api/student/courses/{course_id}/enroll",
        headers={"X-CSRF-Token": csrf_s1},
    )
    assert enr_dup.status_code == 409

    # Pending student cannot start quiz before teacher approval
    blocked = client.post(
        "/api/quizzes/start",
        json={"topic_id": topic_id},
        headers={"X-CSRF-Token": csrf_s1},
    )
    assert blocked.status_code == 403

    # Teacher approves Student 1's enrollment
    csrf_t_approve = _login(client, "teach@als.test", "Pass123")
    approve = client.patch(
        f"/api/teacher/enrollments/{enrollment_id}",
        json={"status": "approved"},
        headers={"X-CSRF-Token": csrf_t_approve},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "approved"

    # Re-login as Student 1 and start quiz
    csrf_s1 = _login(client, "stu1@als.test", "Pass123")
    start_resp = client.post(
        "/api/quizzes/start",
        json={"topic_id": topic_id},
        headers={"X-CSRF-Token": csrf_s1},
    )
    assert start_resp.status_code == 201
    state1 = start_resp.json()
    session_id = state1["session_id"]
    assert state1["total_questions"] == 2
    q1 = state1["current_question"]
    assert "explanation" not in q1
    assert all("is_correct" not in opt for opt in q1["options"])

    # Submit correct answer for Q1
    fb1 = client.post(
        f"/api/quizzes/{session_id}/answer",
        json={
            "question_id": q1["id"],
            "selected_option_id": correct_option_by_q[q1["id"]],
            "response_time_seconds": 4,
        },
        headers={"X-CSRF-Token": csrf_s1},
    )
    assert fb1.status_code == 200
    assert fb1.json()["is_correct"] is True
    assert fb1.json()["session_completed"] is False

    # Duplicate answer submission for Q1 rejected
    dup_ans = client.post(
        f"/api/quizzes/{session_id}/answer",
        json={
            "question_id": q1["id"],
            "selected_option_id": correct_option_by_q[q1["id"]],
            "response_time_seconds": 2,
        },
        headers={"X-CSRF-Token": csrf_s1},
    )
    assert dup_ans.status_code == 409

    # Fetch Q2 and submit incorrect answer
    state2 = client.get(f"/api/quizzes/{session_id}").json()
    q2 = state2["current_question"]
    fb2 = client.post(
        f"/api/quizzes/{session_id}/answer",
        json={
            "question_id": q2["id"],
            "selected_option_id": wrong_option_by_q[q2["id"]],
            "response_time_seconds": 6,
        },
        headers={"X-CSRF-Token": csrf_s1},
    )
    assert fb2.status_code == 200
    assert fb2.json()["is_correct"] is False
    assert fb2.json()["session_completed"] is True

    # Verify calculated results (1/2 = 50.0%)
    res = client.get(f"/api/quizzes/{session_id}/results")
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["total_questions"] == 2
    assert res_data["correct_answers"] == 1
    assert res_data["score_percentage"] == 50.0

    # Student 2 cannot access Student 1's quiz session or results
    _login(client, "stu2@als.test", "Pass123")
    assert client.get(f"/api/quizzes/{session_id}").status_code == 403
    assert client.get(f"/api/quizzes/{session_id}/results").status_code == 403

