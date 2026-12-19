"""
Phase 4 Bayesian Knowledge Tracing (BKT), Adaptive Selection,
Personalised Recommendations, and Teacher Analytics Tests.
"""

import pytest

from app.ml.bkt import (
    BKTParameters,
    predict_correct_probability,
    recommend_difficulty,
    update_mastery,
)
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Question, QuestionOption, StudentMastery
from app.models.user import User
from app.utils.security import hash_password


def _seed_user(db_factory, name: str, email: str, password: str, role: str) -> User:
    with db_factory() as db:
        u = User(
            full_name=name,
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        return u


def _login(client, email: str, password: str) -> str:
    client.cookies.clear()
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return client.cookies.get("csrf_token")


def _add_question(db, topic_id: int, text: str, difficulty: str) -> int:
    q = Question(
        topic_id=topic_id,
        question_text=text,
        difficulty=difficulty,
        explanation=f"Explanation for {text}",
    )
    for idx in range(4):
        q.options.append(QuestionOption(option_text=f"Opt {idx}", is_correct=(idx == 0)))
    db.add(q)
    db.commit()
    db.refresh(q)
    return q.id


def test_bkt_formula_correct_and_incorrect_exact_values():
    """Verify BKT posterior + transition against independently calculated values."""
    params = BKTParameters(p_l0=0.20, p_t=0.10, p_g=0.20, p_s=0.10)

    # Correct: posterior = (0.2*0.9) / (0.2*0.9 + 0.8*0.2) = 0.18 / 0.34 = 9/17
    # new = 9/17 + (8/17)*0.10 = 0.5764705882...
    m_correct = update_mastery(0.20, is_correct=True, params=params)
    assert m_correct == pytest.approx(0.5764705882, abs=1e-6)

    # Incorrect: posterior = (0.2*0.1) / (0.2*0.1 + 0.8*0.8) = 0.02 / 0.66 = 1/33
    # new = 1/33 + (32/33)*0.10 = 0.1272727272...
    m_incorrect = update_mastery(0.20, is_correct=False, params=params)
    assert m_incorrect == pytest.approx(0.1272727272, abs=1e-6)

    # P(correct before) = 0.2*0.9 + 0.8*0.2 = 0.34
    assert predict_correct_probability(0.20, params=params) == pytest.approx(0.34, abs=1e-6)


def test_bkt_valid_probability_range_and_difficulty_thresholds():
    """Probabilities stay in [0, 1] and thresholds map to easy/medium/hard."""
    for p in (0.0, 0.20, 0.50, 0.99, 1.0):
        for outcome in (True, False):
            val = update_mastery(p, outcome)
            assert 0.0 <= val <= 1.0

    assert recommend_difficulty(0.20) == "easy"
    assert recommend_difficulty(0.39) == "easy"
    assert recommend_difficulty(0.40) == "medium"
    assert recommend_difficulty(0.74) == "medium"
    assert recommend_difficulty(0.75) == "hard"
    assert recommend_difficulty(0.95) == "hard"


def test_dynamic_adaptive_selection_fallback_and_persistence(client, test_db_session_factory):
    """
    Tests:
    - Easy -> Medium -> Hard dynamic selection after answers
    - Difficulty fallback when target difficulty is unavailable
    - No duplicate questions in a session
    - No duplicate mastery update on duplicate submission
    - Separate mastery per student and topic
    - Mastery persistence across DB sessions
    """
    teacher = _seed_user(test_db_session_factory, "Teacher", "t@als.test", "Pass123", "teacher")
    s1 = _seed_user(test_db_session_factory, "Student 1", "s1@als.test", "Pass123", "student")
    s2 = _seed_user(test_db_session_factory, "Student 2", "s2@als.test", "Pass123", "student")

    with test_db_session_factory() as db:
        course = Course(title="Adaptive Course", description="Test", teacher_id=teacher.id)
        db.add(course)
        db.commit()
        db.refresh(course)

        t1 = Topic(course_id=course.id, title="Topic 1", description="All levels")
        t2 = Topic(course_id=course.id, title="Topic 2", description="Only hard")
        db.add_all([t1, t2])
        db.commit()
        db.refresh(t1)
        db.refresh(t2)

        db.add_all(
            [
                Enrollment(student_id=s1.id, course_id=course.id, status="approved"),
                Enrollment(student_id=s2.id, course_id=course.id, status="approved"),
            ]
        )
        db.commit()

        # Topic 1 has 2 easy, 2 medium, 2 hard
        for i in range(2):
            _add_question(db, t1.id, f"Easy Q{i}", "easy")
            _add_question(db, t1.id, f"Med Q{i}", "medium")
            _add_question(db, t1.id, f"Hard Q{i}", "hard")

        # Topic 2 has ONLY hard questions (tests fallback from easy -> hard)
        _add_question(db, t2.id, "Only Hard Q1", "hard")

        t1_id, t2_id = t1.id, t2.id

    csrf1 = _login(client, "s1@als.test", "Pass123")

    # Start Topic 1 quiz -> initial mastery 0.20 -> must select Easy
    start1 = client.post(
        "/api/quizzes/start",
        json={"topic_id": t1_id},
        headers={"X-CSRF-Token": csrf1},
    ).json()
    sess_id = start1["session_id"]
    q1 = start1["current_question"]
    assert q1["difficulty"] == "easy"

    # Refreshing GET /api/quizzes/{sess_id} returns the exact same question
    refresh1 = client.get(f"/api/quizzes/{sess_id}").json()
    assert refresh1["current_question"]["id"] == q1["id"]

    # Answer Q1 correctly -> mastery becomes 0.5765 -> next question must be Medium
    fb1 = client.post(
        f"/api/quizzes/{sess_id}/answer",
        json={"question_id": q1["id"], "selected_option_id": q1["options"][0]["id"], "response_time_seconds": 3},
        headers={"X-CSRF-Token": csrf1},
    ).json()
    assert fb1["mastery_after"] == pytest.approx(0.5765, abs=1e-3)
    assert fb1["next_difficulty"] == "medium"

    # Duplicate submission must be rejected (409) and NOT update mastery again
    dup = client.post(
        f"/api/quizzes/{sess_id}/answer",
        json={"question_id": q1["id"], "selected_option_id": q1["options"][0]["id"], "response_time_seconds": 1},
        headers={"X-CSRF-Token": csrf1},
    )
    assert dup.status_code == 409

    # Fetch Q2 -> must be Medium and different from Q1
    state2 = client.get(f"/api/quizzes/{sess_id}").json()
    q2 = state2["current_question"]
    assert q2["id"] != q1["id"]
    assert q2["difficulty"] == "medium"

    # Answer Q2 correctly -> mastery >= 0.75 -> next question must be Hard
    fb2 = client.post(
        f"/api/quizzes/{sess_id}/answer",
        json={"question_id": q2["id"], "selected_option_id": q2["options"][0]["id"], "response_time_seconds": 4},
        headers={"X-CSRF-Token": csrf1},
    ).json()
    assert fb2["mastery_after"] >= 0.75
    assert fb2["next_difficulty"] == "hard"

    state3 = client.get(f"/api/quizzes/{sess_id}").json()
    q3 = state3["current_question"]
    assert q3["id"] not in (q1["id"], q2["id"])
    assert q3["difficulty"] == "hard"

    # Verify mastery persisted in SQLite and Student 2 remains independent
    with test_db_session_factory() as db:
        sm_s1 = db.query(StudentMastery).filter_by(student_id=s1.id, topic_id=t1_id).first()
        sm_s2 = db.query(StudentMastery).filter_by(student_id=s2.id, topic_id=t1_id).first()
        assert sm_s1 is not None
        assert sm_s1.total_attempts == 2
        assert sm_s1.mastery_probability >= 0.75
        assert sm_s2 is None

    # Topic 2 fallback test: mastery=0.20 (wants easy), only hard exists -> falls back to hard
    start2 = client.post(
        "/api/quizzes/start",
        json={"topic_id": t2_id},
        headers={"X-CSRF-Token": csrf1},
    ).json()
    assert start2["current_question"]["difficulty"] == "hard"

    # Unattempted topic handling in /api/student/progress
    prog = client.get("/api/student/progress").json()
    assert prog["unattempted_topics_count"] == 1
    assert prog["unattempted_topics"][0]["mastery_probability"] is None


def test_teacher_analytics_ownership_isolation(client, test_db_session_factory):
    """Teacher analytics only exposes courses and students owned by that teacher."""
    t1 = _seed_user(test_db_session_factory, "Teacher 1", "t1@als.test", "Pass123", "teacher")
    t2 = _seed_user(test_db_session_factory, "Teacher 2", "t2@als.test", "Pass123", "teacher")
    s1 = _seed_user(test_db_session_factory, "Student 1", "stu1@als.test", "Pass123", "student")

    with test_db_session_factory() as db:
        c1 = Course(title="T1 Course", description="Owned by T1", teacher_id=t1.id)
        db.add(c1)
        db.commit()
        db.refresh(c1)
        top1 = Topic(course_id=c1.id, title="T1 Topic", description="Desc")
        db.add(top1)
        db.commit()
        db.refresh(top1)
        db.add(Enrollment(student_id=s1.id, course_id=c1.id, status="approved"))
        db.add(
            StudentMastery(
                student_id=s1.id,
                topic_id=top1.id,
                mastery_probability=0.15,
                total_attempts=2,
                correct_attempts=0,
            )
        )
        db.commit()

    # T1 sees the student and low mastery indicator
    _login(client, "t1@als.test", "Pass123")
    a1 = client.get("/api/teacher/analytics").json()
    assert len(a1["heatmap"]) == 1
    assert len(a1["low_mastery_indicators"]) == 1

    # T2 sees nothing from T1's course
    _login(client, "t2@als.test", "Pass123")
    a2 = client.get("/api/teacher/analytics").json()
    assert len(a2["heatmap"]) == 0
    assert len(a2["topics"]) == 0

