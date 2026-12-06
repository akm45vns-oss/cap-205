"""
SQLAlchemy engine, session factory, SQLite foreign-key enforcement,
and database initialization / health check utilities.
"""

from typing import Generator, Tuple

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()
db_url = settings.sqlalchemy_database_url
is_sqlite = db_url.startswith("sqlite")

connect_args = {"check_same_thread": False} if is_sqlite else {}

engine = create_engine(
    db_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    echo=False,
)

# Enable SQLite foreign-key constraint enforcement on every connection.
if is_sqlite:
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _migrate_sqlite_phase4() -> None:
    """
    Safely add Phase 4 columns to existing SQLite `attempts` table if missing,
    and reconstruct `student_mastery` from any genuine historical attempts.
    """
    if not is_sqlite:
        return

    with engine.begin() as conn:
        cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(attempts)")).fetchall()
        }
        if cols:
            if "mastery_before" not in cols:
                conn.execute(text("ALTER TABLE attempts ADD COLUMN mastery_before FLOAT"))
            if "mastery_after" not in cols:
                conn.execute(text("ALTER TABLE attempts ADD COLUMN mastery_after FLOAT"))
            if "difficulty_at_attempt" not in cols:
                conn.execute(
                    text("ALTER TABLE attempts ADD COLUMN difficulty_at_attempt VARCHAR(20)")
                )

    # Reconstruct mastery for any historical attempts lacking mastery_after
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from app.ml.bkt import BKTParameters, update_mastery
    from app.models.quiz import Attempt, Question, StudentMastery

    params = BKTParameters()
    with SessionLocal() as db:
        unmigrated = list(
            db.scalars(
                select(Attempt)
                .where(Attempt.mastery_after.is_(None))
                .options(selectinload(Attempt.question))
                .order_by(Attempt.attempted_at.asc(), Attempt.id.asc())
            ).all()
        )
        if not unmigrated:
            return

        mastery_cache: dict[tuple[int, int], StudentMastery] = {}
        for att in unmigrated:
            topic_id = att.question.topic_id
            key = (att.student_id, topic_id)
            if key not in mastery_cache:
                existing = db.scalar(
                    select(StudentMastery).where(
                        StudentMastery.student_id == att.student_id,
                        StudentMastery.topic_id == topic_id,
                    )
                )
                if not existing:
                    existing = StudentMastery(
                        student_id=att.student_id,
                        topic_id=topic_id,
                        mastery_probability=params.p_l0,
                        total_attempts=0,
                        correct_attempts=0,
                    )
                    db.add(existing)
                    db.flush()
                mastery_cache[key] = existing

            sm = mastery_cache[key]
            prior = sm.mastery_probability
            posterior = update_mastery(prior, att.is_correct, params)
            att.mastery_before = prior
            att.mastery_after = posterior
            att.difficulty_at_attempt = att.question.difficulty
            sm.mastery_probability = posterior
            sm.total_attempts += 1
            if att.is_correct:
                sm.correct_attempts += 1
            sm.updated_at = att.attempted_at

        db.commit()


def init_db() -> None:
    """
    Import all ORM models and create tables if they do not exist.
    Automatically creates adaptive_learning.db on first startup and runs safe Phase 4 migration.
    """
    from app.models import course, quiz, user  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_phase4()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it safely."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> Tuple[bool, str]:
    """
    Execute a lightweight SELECT 1 query to verify database connectivity.
    Returns (is_connected, detail_message).
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        db_type = "SQLite" if is_sqlite else "Database"
        return True, f"{db_type} connection successful"
    except SQLAlchemyError as exc:
        return False, f"Database unavailable ({type(exc).__name__})"
