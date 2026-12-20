"""
SQLAlchemy engine, session factory, SQLite foreign-key enforcement,
and database initialization / health check utilities.
"""

from typing import Generator, Tuple

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

def normalize_database_url(raw_url: str) -> str:
    """
    Normalize hosted PostgreSQL URLs (Render, Neon, Supabase) to SQLAlchemy's
    psycopg v3 driver scheme while leaving SQLite and explicit driver URLs intact.
    """
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw_url


settings = get_settings()
db_url = normalize_database_url(settings.sqlalchemy_database_url)
is_sqlite = db_url.startswith("sqlite")
is_postgres = db_url.startswith("postgresql")

connect_args = {"check_same_thread": False} if is_sqlite else {}
engine_kwargs: dict = {"pool_pre_ping": True, "echo": False}
if is_postgres:
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(
    db_url,
    connect_args=connect_args,
    **engine_kwargs,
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


def _migrate_sqlite_classroom_upgrade() -> None:
    """
    Safely add classroom management columns to existing SQLite tables:
    - courses.class_code (backfilled with unique CLS-XXXXXX codes)
    - enrollments.status (existing rows default to 'approved' for continuity)
    - enrollments.reviewed_at, enrollments.reviewed_by
    """
    if not is_sqlite:
        return

    from app.models.course import generate_class_code

    with engine.begin() as conn:
        course_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(courses)")).fetchall()
        }
        if course_cols and "class_code" not in course_cols:
            conn.execute(text("ALTER TABLE courses ADD COLUMN class_code VARCHAR(16)"))

        if course_cols:
            existing_codes = {
                row[0]
                for row in conn.execute(
                    text("SELECT class_code FROM courses WHERE class_code IS NOT NULL")
                ).fetchall()
            }
            missing_ids = [
                row[0]
                for row in conn.execute(
                    text("SELECT id FROM courses WHERE class_code IS NULL OR class_code = ''")
                ).fetchall()
            ]
            for cid in missing_ids:
                code = generate_class_code()
                while code in existing_codes:
                    code = generate_class_code()
                existing_codes.add(code)
                conn.execute(
                    text("UPDATE courses SET class_code = :code WHERE id = :cid"),
                    {"code": code, "cid": cid},
                )
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_courses_class_code "
                    "ON courses (class_code)"
                )
            )

        enr_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(enrollments)")).fetchall()
        }
        if enr_cols:
            if "status" not in enr_cols:
                conn.execute(
                    text(
                        "ALTER TABLE enrollments "
                        "ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'approved'"
                    )
                )
            if "reviewed_at" not in enr_cols:
                conn.execute(text("ALTER TABLE enrollments ADD COLUMN reviewed_at DATETIME"))
            if "reviewed_by" not in enr_cols:
                conn.execute(text("ALTER TABLE enrollments ADD COLUMN reviewed_by INTEGER"))
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_enrollments_status "
                    "ON enrollments (status)"
                )
            )


def _migrate_practice_catalog(conn) -> None:
    """Upgrade existing installations in place without changing content or enrollment IDs."""
    inspector = inspect(conn)

    def has_column(table, name):
        return any(col["name"] == name for col in inspector.get_columns(table))

    if not has_column("courses", "is_public"):
        conn.execute(text("ALTER TABLE courses ADD COLUMN is_public BOOLEAN NOT NULL DEFAULT FALSE"))

    # Only the seeder's own records identify syllabus subjects. Never infer
    # public visibility from titles, account IDs or missing enrollments.
    if inspector.has_table("syllabus_seed_state"):
        conn.execute(text("""
            UPDATE courses SET is_public = TRUE WHERE NOT is_public
            AND id IN (SELECT course_id FROM syllabus_seed_state WHERE unit_key = '__meta__')
            AND NOT EXISTS (SELECT 1 FROM classrooms WHERE classrooms.id = courses.id)
        """))
    conn.execute(text("""
        INSERT INTO classrooms (id)
        SELECT id FROM courses WHERE NOT is_public
        AND NOT EXISTS (SELECT 1 FROM classrooms WHERE classrooms.id = courses.id)
    """))

    for table, source, key in (
        ("quiz_sessions", "topics", "topic_id"),
        ("question_set_submissions", "question_sets", "question_set_id"),
    ):
        if not has_column(table, "classroom_id"):
            conn.execute(text(
                f"ALTER TABLE {table} ADD COLUMN classroom_id INTEGER "
                "REFERENCES classrooms(id) ON DELETE RESTRICT"
            ))
            # Run only when adding the column. A later NULL is intentional self-study.
            conn.execute(text(f"""
                UPDATE {table} SET classroom_id = (
                    SELECT c.id FROM {source} s JOIN classrooms c ON c.id = s.course_id
                    WHERE s.id = {table}.{key}
                )
            """))
            conn.execute(text(
                f"CREATE INDEX IF NOT EXISTS ix_{table}_classroom_id ON {table}(classroom_id)"
            ))

    if conn.dialect.name == "postgresql":
        for table in ("classrooms", "classroom_courses", "classroom_question_sets"):
            conn.execute(text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
            for role in ("anon", "authenticated"):
                if conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": role}):
                    conn.execute(text(f"REVOKE ALL ON TABLE {table} FROM {role}"))


def init_db() -> None:
    """
    Import all ORM models and create tables if they do not exist.
    Automatically creates adaptive_learning.db on first startup and runs safe migrations.
    """
    from app.models import assessment, course, quiz, user  # noqa: F401

    if is_sqlite:
        Base.metadata.create_all(bind=engine)
        _migrate_sqlite_phase4()
        _migrate_sqlite_classroom_upgrade()
    with engine.begin() as conn:
        if not is_sqlite:
            # Keep schema creation, permissions and migration in one PostgreSQL transaction.
            conn.execute(text("SELECT pg_advisory_xact_lock(205001)"))
            Base.metadata.create_all(bind=conn)
        _migrate_practice_catalog(conn)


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
        db_type = "SQLite" if is_sqlite else ("PostgreSQL" if is_postgres else "Database")
        return True, f"{db_type} connection successful"
    except SQLAlchemyError as exc:
        return False, f"Database unavailable ({type(exc).__name__})"
