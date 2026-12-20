"""
Course content, managed classrooms, assignments and enrollment.
"""

import secrets
import string
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, event, false, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.ext.associationproxy import association_proxy
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.database import Base

_CODE_ALPHABET = string.ascii_uppercase + string.digits


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


def generate_class_code(length: int = 6) -> str:
    """Generate a readable unique classroom join code, e.g. CLS-A7K9M2."""
    suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))
    return f"CLS-{suffix}"


class Course(Base):
    """Public practice material or a classroom’s own private content."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    class_code: Mapped[str] = mapped_column(
        String(16), unique=True, index=True, nullable=False, default=generate_class_code
    )
    teacher_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    teacher = relationship("User")
    topics = relationship("Topic", back_populates="course", cascade="all, delete-orphan")
    enrollments = relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")
    question_sets = relationship(
        "QuestionSet", back_populates="course", cascade="all, delete-orphan"
    )


class Classroom(Base):
    """A managed group with its own private course for custom topics and sets.

    The shared primary key preserves legacy enrollment and content IDs. Each
    class owns its code and teacher through that course, never through a link
    to a public course.
    """

    __tablename__ = "classrooms"

    id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    content = relationship("Course")
    teacher_id = association_proxy("content", "teacher_id")
    join_code = association_proxy("content", "class_code")
    enrollments = association_proxy("content", "enrollments")
    courses = relationship("Course", secondary="classroom_courses", viewonly=True)
    question_sets = relationship("QuestionSet", secondary="classroom_question_sets", viewonly=True)


class ClassroomCourse(Base):
    """Assign all topics and published sets of a course to a classroom."""

    __tablename__ = "classroom_courses"

    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)


class ClassroomQuestionSet(Base):
    """Assign one published set without granting the rest of its course."""

    __tablename__ = "classroom_question_sets"

    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), primary_key=True)
    question_set_id: Mapped[int] = mapped_column(ForeignKey("question_sets.id", ondelete="CASCADE"), primary_key=True)


@event.listens_for(Course, "after_insert")
def create_managed_classroom(_mapper, connection, course: Course) -> None:
    if not course.is_public:
        connection.execute(Classroom.__table__.insert().values(id=course.id))


class Topic(Base):
    """Topic belonging to a course / classroom."""

    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("course_id", "title", name="uq_course_topic_title"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    course = relationship("Course", back_populates="topics")
    questions = relationship("Question", back_populates="topic", cascade="all, delete-orphan")


class Enrollment(Base):
    """Student enrollment request / approval in a course / classroom."""

    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_student_course_enrollment"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    classroom_id = synonym("course_id")
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    student = relationship("User", foreign_keys=[student_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])
    course = relationship("Course", back_populates="enrollments")
