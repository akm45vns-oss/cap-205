"""
Phase 2 Authentication, RBAC, and Persistence Tests (isolated SQLite DB).
"""

from app.models.user import User
from app.utils.security import hash_password


def test_student_registration_success(client):
    """POST /api/auth/register creates a student account and sets auth cookies."""
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Student",
            "email": "newstudent@als.test",
            "password": "Password123",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["user"]["email"] == "newstudent@als.test"
    assert data["user"]["role"] == "student"
    assert data["redirect_url"] == "/student/dashboard.html"
    assert "password_hash" not in data["user"]
    assert "access_token" in client.cookies
    assert "csrf_token" in client.cookies


def test_duplicate_email_rejected(client):
    """Registering the same email twice returns 409 Conflict."""
    payload = {
        "full_name": "First User",
        "email": "duplicate@als.test",
        "password": "Password123",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/auth/register", json=payload)
    assert second.status_code == 409


def test_login_success_and_wrong_password_rejected(client):
    """Valid credentials succeed; wrong password returns 401."""
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Login User",
            "email": "loginuser@als.test",
            "password": "CorrectPassword1",
        },
    )
    client.cookies.clear()

    bad = client.post(
        "/api/auth/login",
        json={"email": "loginuser@als.test", "password": "WrongPassword"},
    )
    assert bad.status_code == 401

    good = client.post(
        "/api/auth/login",
        json={"email": "loginuser@als.test", "password": "CorrectPassword1"},
    )
    assert good.status_code == 200
    assert good.json()["user"]["email"] == "loginuser@als.test"


def test_protected_me_and_logout(client):
    """GET /api/auth/me requires authentication and fails after logout."""
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    client.post(
        "/api/auth/register",
        json={
            "full_name": "Session User",
            "email": "session@als.test",
            "password": "Password123",
        },
    )
    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "session@als.test"

    csrf = client.cookies.get("csrf_token")
    logout_resp = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout_resp.status_code == 200

    me_after = client.get("/api/auth/me")
    assert me_after.status_code == 401


def test_role_based_access_control(client, test_db_session_factory):
    """Students cannot access admin endpoints; admins can list and toggle users."""
    with test_db_session_factory() as db:
        db.add(
            User(
                full_name="Seeded Admin",
                email="admin@als.test",
                password_hash=hash_password("AdminPass123"),
                role="admin",
                is_active=True,
            )
        )
        db.commit()

    # Register and log in as student
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Regular Student",
            "email": "student1@als.test",
            "password": "Password123",
        },
    )
    forbidden = client.get("/api/admin/users")
    assert forbidden.status_code == 403

    # Log in as admin
    client.cookies.clear()
    login_admin = client.post(
        "/api/auth/login",
        json={"email": "admin@als.test", "password": "AdminPass123"},
    )
    assert login_admin.status_code == 200
    assert login_admin.json()["redirect_url"] == "/admin/dashboard.html"

    admin_users = client.get("/api/admin/users")
    assert admin_users.status_code == 200
    summary = admin_users.json()
    assert summary["total_users"] == 2
    assert summary["student_count"] == 1
    assert summary["admin_count"] == 1


def test_user_data_persists_across_sessions(test_db_session_factory):
    """Data written in one SQLAlchemy session is readable from a fresh session."""
    with test_db_session_factory() as db1:
        db1.add(
            User(
                full_name="Persisted User",
                email="persist@als.test",
                password_hash=hash_password("Persist123"),
                role="teacher",
                is_active=True,
            )
        )
        db1.commit()

    with test_db_session_factory() as db2:
        found = db2.query(User).filter(User.email == "persist@als.test").first()
        assert found is not None
        assert found.full_name == "Persisted User"
        assert found.role == "teacher"

