"""Check the startup seeder against an isolated, disposable catalog."""

import pytest
from sqlalchemy import func, select

from app import seed
from app.models.course import Course, Enrollment
from app.models.user import User


@pytest.mark.parametrize(
    ("environment", "sample_count"),
    [("production", 0), ("development", 3)],
)
def test_startup_seeding(environment, sample_count, monkeypatch, test_db_session_factory):
    monkeypatch.setattr(seed, "SessionLocal", test_db_session_factory)
    monkeypatch.setattr(seed, "init_db", lambda: None)
    monkeypatch.setattr(seed.get_settings(), "app_env", environment)

    seed.main()
    with test_db_session_factory() as db:
        teacher = db.scalar(select(User).where(User.email == "teacher@als.test"))
        db.add(Course(title="Existing classroom", teacher_id=teacher.id))
        db.commit()

    seed.main()
    with test_db_session_factory() as db:
        titles = list(db.scalars(select(Course.title)))
        assert "Existing classroom" in titles
        assert len(titles) == 1 + sample_count
        assert db.scalar(select(func.count()).select_from(Enrollment)) == sample_count
        assert db.scalar(select(func.count()).select_from(User)) == 3
