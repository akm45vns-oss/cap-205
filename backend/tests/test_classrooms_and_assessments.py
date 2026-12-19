"""
Classroom Management, Enrollment Approval, Question Sets, Marks,
Student Profile, and Teacher RBAC Tests.
"""


def _login(client, email: str, password: str) -> str:
    client.cookies.clear()
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return client.cookies.get("csrf_token")


def test_teacher_and_student_registration_rbac(client):
    """Separate Student and Teacher registration flows assign exact server-side roles."""
    reg_t = client.post(
        "/api/auth/register/teacher",
        json={"full_name": "Teacher One", "email": "t_one@als.test", "password": "Password123"},
    )
    assert reg_t.status_code == 201, reg_t.text
    assert reg_t.json()["user"]["role"] == "teacher"
    assert reg_t.json()["redirect_url"] == "/teacher/dashboard.html"

    # Attempt privilege escalation via student endpoint
    reg_s = client.post(
        "/api/auth/register/student",
        json={
            "full_name": "Student One",
            "email": "s_one@als.test",
            "password": "Password123",
            "role": "admin",
        },
    )
    assert reg_s.status_code == 201, reg_s.text
    assert reg_s.json()["user"]["role"] == "student"

    # Student cannot hit teacher routes
    assert client.get("/api/teacher/courses").status_code == 403


def test_classroom_join_approval_question_set_and_grading_lifecycle(client):
    """End-to-end classroom join-by-code, approval gate, question set grading, and analytics."""
    # 1. Register Teacher A, Teacher B, and Student A
    client.post(
        "/api/auth/register/teacher",
        json={"full_name": "Teacher A", "email": "ta_cls@als.test", "password": "Password123"},
    )
    csrf_ta = client.cookies.get("csrf_token")

    # Create classroom with auto-generated unique class code
    cls_resp = client.post(
        "/api/teacher/courses",
        json={"title": "Algorithms Class", "description": "Sorting and searching"},
        headers={"X-CSRF-Token": csrf_ta},
    )
    assert cls_resp.status_code == 201, cls_resp.text
    course_id = cls_resp.json()["id"]
    class_code = cls_resp.json()["class_code"]
    assert class_code.startswith("CLS-")

    # Create a draft question set
    qs_resp = client.post(
        f"/api/teacher/courses/{course_id}/question-sets",
        json={"title": "Midterm Quiz", "description": "Two graded questions"},
        headers={"X-CSRF-Token": csrf_ta},
    )
    assert qs_resp.status_code == 201, qs_resp.text
    set_id = qs_resp.json()["id"]

    # Publishing empty question set fails
    pub_empty = client.patch(
        f"/api/teacher/question-sets/{set_id}/publish",
        json={"is_published": True},
        headers={"X-CSRF-Token": csrf_ta},
    )
    assert pub_empty.status_code == 400

    # Add two inline questions worth 2 marks and 3 marks (total = 5 marks)
    add1 = client.post(
        f"/api/teacher/question-sets/{set_id}/questions",
        json={
            "marks": 2,
            "new_question": {
                "question_text": "What is binary search time complexity?",
                "difficulty": "easy",
                "explanation": "Binary search halves the range each step.",
                "options": [
                    {"option_text": "O(n)", "is_correct": False},
                    {"option_text": "O(log n)", "is_correct": True},
                    {"option_text": "O(n^2)", "is_correct": False},
                    {"option_text": "O(1)", "is_correct": False},
                ],
            },
        },
        headers={"X-CSRF-Token": csrf_ta},
    )
    assert add1.status_code == 201, add1.text
    q1_id = add1.json()["items"][0]["question_id"]
    q1_correct = next(o["id"] for o in add1.json()["items"][0]["options"] if o["is_correct"])

    add2 = client.post(
        f"/api/teacher/question-sets/{set_id}/questions",
        json={
            "marks": 3,
            "new_question": {
                "question_text": "Which structure follows LIFO?",
                "difficulty": "easy",
                "explanation": "Stacks remove the most recently pushed item first.",
                "options": [
                    {"option_text": "Queue", "is_correct": False},
                    {"option_text": "Stack", "is_correct": True},
                    {"option_text": "Heap", "is_correct": False},
                    {"option_text": "Graph", "is_correct": False},
                ],
            },
        },
        headers={"X-CSRF-Token": csrf_ta},
    )
    assert add2.status_code == 201, add2.text
    assert add2.json()["total_marks"] == 5.0
    q2_id = add2.json()["items"][1]["question_id"]
    q2_wrong = next(o["id"] for o in add2.json()["items"][1]["options"] if not o["is_correct"])

    # 2. Student registers & joins by class code (starts as pending)
    client.cookies.clear()
    client.post(
        "/api/auth/register/student",
        json={"full_name": "Student A", "email": "sa_cls@als.test", "password": "Password123"},
    )
    csrf_sa = client.cookies.get("csrf_token")

    join_resp = client.post(
        "/api/student/classrooms/join-by-code",
        json={"class_code": class_code.lower()},
        headers={"X-CSRF-Token": csrf_sa},
    )
    assert join_resp.status_code == 201, join_resp.text
    enrollment_id = join_resp.json()["id"]
    assert join_resp.json()["status"] == "pending"

    # Pending student cannot view classroom question sets or start draft/published sets
    assert client.get(f"/api/student/courses/{course_id}/question-sets").status_code == 403
    assert (
        client.post(
            f"/api/student/question-sets/{set_id}/start",
            headers={"X-CSRF-Token": csrf_sa},
        ).status_code
        == 403
    )

    # 3. Teacher B cannot approve Teacher A's enrollment or edit Teacher A's question set
    client.cookies.clear()
    client.post(
        "/api/auth/register/teacher",
        json={"full_name": "Teacher B", "email": "tb_cls@als.test", "password": "Password123"},
    )
    csrf_tb = client.cookies.get("csrf_token")
    assert (
        client.patch(
            f"/api/teacher/enrollments/{enrollment_id}",
            json={"status": "approved"},
            headers={"X-CSRF-Token": csrf_tb},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/teacher/question-sets/{set_id}/publish",
            json={"is_published": True},
            headers={"X-CSRF-Token": csrf_tb},
        ).status_code
        == 403
    )

    # 4. Teacher A approves Student A, verifies draft still hidden before publish
    csrf_ta = _login(client, "ta_cls@als.test", "Password123")
    rev = client.patch(
        f"/api/teacher/enrollments/{enrollment_id}",
        json={"status": "approved"},
        headers={"X-CSRF-Token": csrf_ta},
    )
    assert rev.status_code == 200 and rev.json()["status"] == "approved"

    csrf_sa = _login(client, "sa_cls@als.test", "Password123")
    # Draft set hidden
    assert client.get(f"/api/student/courses/{course_id}/question-sets").json() == []
    assert (
        client.post(
            f"/api/student/question-sets/{set_id}/start",
            headers={"X-CSRF-Token": csrf_sa},
        ).status_code
        == 403
    )

    # 5. Teacher A publishes the question set
    csrf_ta = _login(client, "ta_cls@als.test", "Password123")
    pub = client.patch(
        f"/api/teacher/question-sets/{set_id}/publish",
        json={"is_published": True},
        headers={"X-CSRF-Token": csrf_ta},
    )
    assert pub.status_code == 200 and pub.json()["is_published"] is True

    # 6. Student A starts attempt (answers MUST be hidden) & submits 1 right (2m), 1 wrong (0m)
    csrf_sa = _login(client, "sa_cls@als.test", "Password123")
    listed = client.get(f"/api/student/courses/{course_id}/question-sets").json()
    assert len(listed) == 1 and listed[0]["total_marks"] == 5.0

    started = client.post(
        f"/api/student/question-sets/{set_id}/start",
        headers={"X-CSRF-Token": csrf_sa},
    )
    assert started.status_code == 201, started.text
    sub_id = started.json()["submission_id"]
    for q in started.json()["questions"]:
        assert "explanation" not in q
        assert all("is_correct" not in opt for opt in q["options"])

    graded = client.post(
        f"/api/student/submissions/{sub_id}/submit",
        json={
            "answers": [
                {"question_id": q1_id, "selected_option_id": q1_correct},
                {"question_id": q2_id, "selected_option_id": q2_wrong},
            ]
        },
        headers={"X-CSRF-Token": csrf_sa},
    )
    assert graded.status_code == 200, graded.text
    res = graded.json()
    assert res["marks_obtained"] == 2.0
    assert res["total_marks_possible"] == 5.0
    assert res["percentage"] == 40.0
    assert res["status"] == "submitted"

    # Double submission rejected
    dup_sub = client.post(
        f"/api/student/submissions/{sub_id}/submit",
        json={"answers": [{"question_id": q1_id, "selected_option_id": q1_correct}]},
        headers={"X-CSRF-Token": csrf_sa},
    )
    assert dup_sub.status_code == 409

    # 7. Student profile shows marks & attempt history
    prof = client.get("/api/student/profile").json()
    assert prof["approved_classrooms_count"] == 1
    assert prof["total_sets_attempted"] == 1
    assert prof["total_marks_earned"] == 2.0
    assert prof["total_marks_possible"] == 5.0
    assert prof["average_percentage"] == 40.0
    assert len(prof["history"]) == 1

    # 8. Teacher A classroom analytics reflect Student A's score & average
    csrf_ta = _login(client, "ta_cls@als.test", "Password123")
    analytics = client.get(f"/api/teacher/courses/{course_id}/analytics").json()
    assert analytics["approved_students_count"] == 1
    assert analytics["total_submissions"] == 1
    assert analytics["class_average_percentage"] == 40.0
    assert analytics["students"][0]["total_marks_earned"] == 2.0
