"""
Optional Demonstration Database Preparation Script (Phase 7).

Creates a clean, repeatable separate demonstration SQLite database
(default: demo_adaptive_learning.db) WITHOUT deleting or modifying the active
development database (adaptive_learning.db).

If an existing target database file already exists, it is backed up first
with a timestamped `.bak` copy before recreation.

Simulated student histories are generated strictly through genuine FastAPI
quiz-engine HTTP calls (POST /api/quizzes/start -> /answer -> /complete),
never by inserting fabricated mastery values.

Usage:
    $env:PYTHONPATH="backend"
    .\\.venv\\Scripts\\python.exe ml\\scripts\\create_demo_db.py
"""

import argparse
import shutil
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Question, QuestionOption
from app.models.user import User
from app.seed_data import SAMPLE_COURSES
from app.utils.security import hash_password

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DEMO_DB = ROOT_DIR / "demo_adaptive_learning.db"


def _make_sqlite_engine(db_path: Path):
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        echo=False,
    )

    @event.listens_for(engine, "connect")
    def _set_fk_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    return engine


def _simulate_quiz_via_api(
    client: TestClient,
    session_factory: sessionmaker,
    email: str,
    full_name: str,
    password: str,
    course_ids: list[int],
    topic_id: int,
    answer_pattern: list[bool],
) -> None:
    """
    Register a clearly labelled simulated learner and run a real quiz session
    through the API endpoints so BKT mastery and attempts are 100% genuine.
    """
    reg = client.post(
        "/api/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    if reg.status_code != 201:
        raise RuntimeError(f"Failed to register {email}: {reg.text}")

    csrf = client.cookies.get("csrf_token", "")
    for cid in course_ids:
        enr = client.post(
            f"/api/student/courses/{cid}/enroll",
            headers={"X-CSRF-Token": csrf},
        )
        if enr.status_code not in (200, 201):
            raise RuntimeError(f"Failed to enroll {email} in course {cid}: {enr.text}")

    start = client.post(
        "/api/quizzes/start",
        json={"topic_id": topic_id},
        headers={"X-CSRF-Token": csrf},
    )
    if start.status_code != 201:
        raise RuntimeError(f"Failed to start quiz for {email}: {start.text}")
    session_id = start.json()["session_id"]

    for want_correct in answer_pattern:
        state = client.get(f"/api/quizzes/{session_id}").json()
        q_id = state["current_question"]["id"]
        with session_factory() as db:
            opts = db.scalars(
                select(QuestionOption).where(QuestionOption.question_id == q_id)
            ).all()
            chosen = next(opt.id for opt in opts if opt.is_correct == want_correct)

        ans = client.post(
            f"/api/quizzes/{session_id}/answer",
            json={
                "question_id": q_id,
                "selected_option_id": chosen,
                "response_time_seconds": 10,
            },
            headers={"X-CSRF-Token": csrf},
        )
        if ans.status_code != 200:
            raise RuntimeError(f"Failed to submit answer for {email}: {ans.text}")

    comp = client.post(
        f"/api/quizzes/{session_id}/complete",
        headers={"X-CSRF-Token": csrf},
    )
    if comp.status_code != 200:
        raise RuntimeError(f"Failed to complete quiz for {email}: {comp.text}")


def build_demo_database(target_path: Path) -> None:
    """Create a fresh demonstration SQLite DB (backing up any existing target first)."""
    default_dev_db = (ROOT_DIR / "adaptive_learning.db").resolve()
    if target_path.resolve() == default_dev_db:
        raise RuntimeError(
            "Refusing to overwrite adaptive_learning.db directly. "
            "Use a separate path (e.g. demo_adaptive_learning.db) or set DATABASE_URL."
        )

    if target_path.exists():
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_path = target_path.with_name(f"{target_path.name}.bak.{ts}")
        shutil.copy2(target_path, backup_path)
        print(f"[BACKUP] Copied existing file to {backup_path}")
        target_path.unlink()

    settings = get_settings()
    engine = _make_sqlite_engine(target_path)
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    course_ids: list[int] = []
    first_topic_id: int | None = None

    with SessionFactory() as db:
        # Standard demonstration accounts (fresh student@als.test preserved for live demo)
        demo_student = User(
            full_name="Demo Student (Fresh)",
            email="student@als.test",
            password_hash=hash_password(settings.demo_student_password),
            role="student",
            is_active=True,
        )
        demo_teacher = User(
            full_name="Demo Teacher",
            email="teacher@als.test",
            password_hash=hash_password(settings.demo_teacher_password),
            role="teacher",
            is_active=True,
        )
        demo_admin = User(
            full_name="System Administrator",
            email="admin@als.test",
            password_hash=hash_password(settings.demo_admin_password),
            role="admin",
            is_active=True,
        )
        db.add_all([demo_student, demo_teacher, demo_admin])
        db.commit()
        db.refresh(demo_student)
        db.refresh(demo_teacher)

        for course_data in SAMPLE_COURSES:
            course = Course(
                title=course_data["title"],
                description=course_data["description"],
                teacher_id=demo_teacher.id,
            )
            db.add(course)
            db.commit()
            db.refresh(course)
            course_ids.append(course.id)

            # Enroll the fresh demonstration student in all 3 sample courses
            db.add(Enrollment(student_id=demo_student.id, course_id=course.id))

            for topic_data in course_data["topics"]:
                topic = Topic(
                    course_id=course.id,
                    title=topic_data["title"],
                    description=topic_data["description"],
                )
                db.add(topic)
                db.commit()
                db.refresh(topic)
                if first_topic_id is None:
                    first_topic_id = topic.id

                for q_data in topic_data["questions"]:
                    q = Question(
                        topic_id=topic.id,
                        question_text=q_data["question_text"],
                        difficulty=q_data["difficulty"],
                        explanation=q_data["explanation"],
                    )
                    for idx, opt_text in enumerate(q_data["options"]):
                        q.options.append(
                            QuestionOption(
                                option_text=opt_text,
                                is_correct=(idx == q_data["correct_index"]),
                            )
                        )
                    db.add(q)
                db.commit()

    def override_get_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    assert first_topic_id is not None
    app.dependency_overrides[get_db] = override_get_db
    try:
        # Clearly labelled simulated learners (NOT real stakeholder data)
        sim_profiles = [
            (
                "sim_strong@als.test",
                "Simulated Learner A (Strong)",
                [True, True, True, True, True],
            ),
            (
                "sim_struggling@als.test",
                "Simulated Learner B (Needs Support)",
                [False, False, False, False, False],
            ),
            (
                "sim_mixed@als.test",
                "Simulated Learner C (Mixed)",
                [False, False, True, True, True],
            ),
        ]
        for email, full_name, pattern in sim_profiles:
            with TestClient(app) as client:
                _simulate_quiz_via_api(
                    client=client,
                    session_factory=SessionFactory,
                    email=email,
                    full_name=full_name,
                    password=settings.demo_student_password,
                    course_ids=course_ids,
                    topic_id=first_topic_id,
                    answer_pattern=pattern,
                )
                print(f"[SIMULATED] Completed genuine quiz scenario for {email}")
    finally:
        app.dependency_overrides.clear()
        engine.dispose()

    print(f"[DONE] Clean demonstration database created at: {target_path}")
    print("       Existing adaptive_learning.db was NOT modified.")
    print("       Note: Simulated learners represent prototype test activity, not field research.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a clean separate demonstration SQLite database."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_DEMO_DB,
        help="Target SQLite path (default: demo_adaptive_learning.db).",
    )
    args = parser.parse_args()
    build_demo_database(args.output)


if __name__ == "__main__":
    main()

