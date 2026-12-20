"""Public practice, managed material, migration and report isolation."""

import secrets

import pytest
from sqlalchemy import create_engine, text

from app.database import _migrate_practice_catalog
from app.models.assessment import QuestionSet, QuestionSetItem
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Question, QuestionOption
from app.models.user import User
from app.utils.security import create_access_token, hash_password


@pytest.fixture
def as_role(client, test_db_session_factory):
    with test_db_session_factory() as db:
        hashed = hash_password(secrets.token_urlsafe(20))
        people = {}
        for name in ("teacher", "other", "student", "admin"):
            role = "teacher" if name == "other" else name
            user = User(full_name=name.title(), email=f"{name}@example.test", role=role,
                        password_hash=hashed, is_active=True)
            db.add(user)
            db.flush()
            people[name] = (user.id, role)
        db.commit()

    def switch(name):
        client.cookies.clear()
        client.cookies.set("access_token", create_access_token(*people[name]))
        csrf = secrets.token_urlsafe()
        client.cookies.set("csrf_token", csrf)
        client.headers["X-CSRF-Token"] = csrf
        return people[name][0]

    return switch


def test_public_creation_and_managed_join_codes(client, as_role):
    as_role("admin")
    path = "/api/teacher/courses"
    assert client.post(path, json={"title": "Private"}).status_code == 403
    created = client.post(path, json={"title": "Open course", "is_public": True})
    assert created.status_code == 201
    assert created.json()["class_code"] == ""
    public = created.json()["id"]
    assert client.post(f"{path}/{public}/question-sets", json={"title": "Example"}).status_code == 201
    as_role("teacher")
    room = client.post(path, json={"title": "Class A"}).json()
    assert not room["is_public"] and room["class_code"].startswith("CLS-")
    assert client.get(f"{path}/{public}").status_code == 403
    as_role("student")
    assert [c["id"] for c in client.get("/api/student/courses").json()] == [public]
    classes = client.get("/api/student/classrooms").json()
    assert [c["id"] for c in classes] == [room["id"]]
    assert classes[0]["class_code"] == ""
    assert client.post(f"/api/student/courses/{public}/enroll").status_code == 404
    join = client.post("/api/student/classrooms/join-by-code", json={"class_code": room["class_code"]})
    assert join.json()["status"] == "pending"


def test_draft_questions_and_pending_assignments_are_locked(client, as_role, test_db_session_factory):
    author = as_role("teacher")
    student = as_role("student")
    with test_db_session_factory() as db:
        course = Course(title="Practice", is_public=True, teacher_id=author)
        topic = Topic(course=course, title="First unit")
        q = Question(topic=topic, question_text="A draft question", difficulty="medium",
                     explanation="Draft", options=[
                         QuestionOption(option_text=str(i), is_correct=i == 0) for i in range(4)
                     ])
        draft = QuestionSet(title="Draft", course=course, created_by=author,
                            items=[QuestionSetItem(question=q)])
        classroom = Course(title="Group", teacher_id=author)
        db.add_all([draft, classroom])
        db.flush()
        db.add(Enrollment(student_id=student, course_id=classroom.id, status="pending"))
        db.commit()
        cid, room, topic_id, sid = course.id, classroom.id, topic.id, draft.id
    assert client.get(f"/api/student/courses/{cid}").json()["topics"][0]["question_count"] == 0
    assert client.post("/api/quizzes/start", json={"topic_id": topic_id}).status_code == 400
    as_role("teacher")
    link = f"/api/teacher/classrooms/{room}/assignments/courses/{cid}"
    assert client.put(link).status_code == 200
    publish = f"/api/teacher/question-sets/{sid}/publish"
    assert client.patch(publish, json={"is_published": True}).status_code == 200
    as_role("student")
    assert client.get(f"/api/student/courses/{room}").json()["topics"] == []
    assert client.post("/api/quizzes/start", json={"topic_id": topic_id, "classroom_id": room}).status_code == 403
    url = f"/api/student/question-sets/{sid}/start"
    assert client.post(url, params={"classroom_id": room}).status_code == 403
    assert client.post(url).status_code == 201
    assert client.post("/api/quizzes/start", json={"topic_id": topic_id}).status_code == 201


def test_one_set_in_three_contexts(client, as_role, test_db_session_factory):
    author = as_role("teacher")
    other = as_role("other")
    student = as_role("student")
    with test_db_session_factory() as db:
        course = Course(title="Open", teacher_id=author, is_public=True)
        topic = Topic(title="Topic", course=course)
        question = Question(topic=topic, question_text="Choose a response", difficulty="easy",
                            explanation="Example", options=[
                                QuestionOption(option_text=str(i), is_correct=i == 0) for i in range(4)
                            ])
        published = QuestionSet(title="Unit one", course=course, created_by=author,
                                items=[QuestionSetItem(question=question)], is_published=True)
        draft = QuestionSet(title="Draft", course=course, created_by=author)
        a = Course(title="Batch A", teacher_id=author)
        b = Course(title="Batch B", teacher_id=other)
        db.add_all([published, draft, a, b])
        db.flush()
        cid, tid, sid, draft_id, first, second = course.id, topic.id, published.id, draft.id, a.id, b.id
        db.add_all([Enrollment(course_id=i, student_id=student, status="approved") for i in (first, second)])
        db.commit()

    def sets(i):
        return client.get(f"/api/student/courses/{i}/question-sets").json()

    def start(scope=None):
        params = {"classroom_id": scope} if scope is not None else {}
        return client.post(f"/api/student/question-sets/{sid}/start", params=params)

    def quiz(scope=None):
        return client.post("/api/quizzes/start", json={"topic_id": tid, "classroom_id": scope})

    def grade(scope, selection):
        response = start(scope)
        assert response.status_code == 201
        data = response.json()
        assert data["classroom_id"] == scope
        item = data["questions"][0]
        assert "is_correct" not in item["options"][0]
        url = f"/api/student/submissions/{data['submission_id']}/submit"
        result = client.post(url, json={"answers": [{
            "question_id": item["question_id"], "selected_option_id": item["options"][selection]["id"]
        }]})
        assert result.status_code == 200
        assert result.json()["classroom_id"] == scope

    assert [s["id"] for s in sets(cid)] == [sid]
    assert start(first).status_code == 403
    assert client.post(f"/api/student/question-sets/{draft_id}/start").status_code == 403
    grade(None, 0)
    as_role("teacher")
    base = "/api/teacher/classrooms"
    course_link = f"{base}/{first}/assignments/courses/{cid}"
    set_link = f"{base}/{second}/assignments/sets/{sid}"
    assert client.put(set_link).status_code == 403
    assert client.put(f"{base}/{first}/assignments/courses/{second}").status_code == 404
    assert client.put(f"{base}/{first}/assignments/sets/{draft_id}").status_code == 404
    assert client.put(course_link).status_code == 200
    assert client.put(course_link).status_code == 200
    as_role("other")
    assert client.put(set_link).status_code == 200
    as_role("student")
    assert sets(first)[0]["attempts_count"] == sets(second)[0]["attempts_count"] == 0
    assert quiz(second).status_code == 403
    grade(first, 1)
    grade(second, 0)
    for scope in (None, first):
        session = quiz(scope).json()
        assert session["classroom_id"] == scope
        q = session["current_question"]
        result = client.post(f"/api/quizzes/{session['session_id']}/answer", json={
            "question_id": q["id"], "selected_option_id": q["options"][0]["id"]
        })
        assert result.status_code == 200

    assert sets(cid)[0]["best_percentage"] == 100
    assert sets(first)[0]["best_percentage"] == 0
    profile = client.get("/api/student/profile").json()
    assert len(profile["history"]) == 5
    assert {r["classroom_id"] for r in profile["history"]} == {None, first, second}
    active = start(second).json()["submission_id"]

    def report(i):
        return client.get(f"/api/teacher/courses/{i}/analytics")

    as_role("teacher")
    assert report(cid).status_code == 404
    assert report(second).status_code == 403
    assert report(first).json()["total_submissions"] == 1
    assert report(first).json()["total_quizzes"] == 1
    assert client.get("/api/teacher/analytics").json()["total_attempts"] == 1
    support = client.get("/api/teacher/risk-overview").json()["live_support"]
    assert support[0]["total_attempts"] == 1
    assert report(first).json()["class_average_percentage"] == 0
    assert len(client.get("/api/teacher/students").json()["quiz_results"]) == 1
    assert client.get(f"/api/teacher/courses/{cid}/question-sets").json()[0]["submission_count"] == 0
    as_role("other")
    assert report(second).json()["class_average_percentage"] == 100
    assert report(second).json()["total_quizzes"] == 0
    assert client.delete(set_link).status_code == 200
    assert report(second).json()["total_submissions"] == 1
    as_role("student")
    assert client.get(f"/api/student/submissions/{active}").status_code == 403
    assert not sets(second)
    assert start(second).status_code == 403
    assert sets(cid)[0]["attempts_count"] == 1


def test_legacy_migration_is_idempotent_and_preserves_work(request):
    engine = create_engine("sqlite://")
    request.addfinalizer(engine.dispose)
    with engine.begin() as conn:
        for sql in (
            "CREATE TABLE courses(id INTEGER PRIMARY KEY, title TEXT)",
            "CREATE TABLE classrooms(id INTEGER PRIMARY KEY REFERENCES courses(id))",
            "CREATE TABLE syllabus_seed_state(course_id INT, unit_key TEXT)",
            "CREATE TABLE topics(id INTEGER PRIMARY KEY, course_id INT)",
            "CREATE TABLE question_sets(id INTEGER PRIMARY KEY, course_id INT)",
            "CREATE TABLE quiz_sessions(topic_id INT)",
            "CREATE TABLE question_set_submissions(question_set_id INT)",
            "INSERT INTO courses VALUES (10,'Java'),(11,'Java')",
            "INSERT INTO syllabus_seed_state VALUES (11,'__meta__')",
            "INSERT INTO topics VALUES (1,10),(2,11)",
            "INSERT INTO question_sets VALUES (3,10),(4,11)",
            "INSERT INTO quiz_sessions VALUES (1),(2)",
            "INSERT INTO question_set_submissions VALUES (3),(4)",
        ):
            conn.execute(text(sql))
        for _ in range(2):
            _migrate_practice_catalog(conn)
            assert conn.execute(text("SELECT id FROM classrooms")).scalars().all() == [10]
            assert conn.execute(text("SELECT id FROM courses WHERE is_public")).scalars().all() == [11]
            for table in ("quiz_sessions", "question_set_submissions"):
                ids = conn.execute(text(f"SELECT classroom_id FROM {table} ORDER BY rowid")).scalars()
                assert list(ids) == [10, None]
