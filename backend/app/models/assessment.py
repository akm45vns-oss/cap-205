"""
Classroom Question Set, Item, Submission, and Answer ORM models.
Extends the platform with graded teacher-authored assessments while
reusing existing Question and QuestionOption records.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class QuestionSet(Base):
    """A teacher-created assessment / question set assigned to a classroom."""

    __tablename__ = "question_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    course = relationship("Course", back_populates="question_sets")
    creator = relationship("User")
    items = relationship(
        "QuestionSetItem",
        back_populates="question_set",
        cascade="all, delete-orphan",
        order_by="QuestionSetItem.order_index, QuestionSetItem.id",
    )
    submissions = relationship(
        "QuestionSetSubmission",
        back_populates="question_set",
        cascade="all, delete-orphan",
    )


class QuestionSetItem(Base):
    """Maps a Question into a QuestionSet with explicit marks and ordering."""

    __tablename__ = "question_set_items"
    __table_args__ = (
        UniqueConstraint("question_set_id", "question_id", name="uq_set_question_item"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    question_set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("question_sets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    marks: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    question_set = relationship("QuestionSet", back_populates="items")
    question = relationship("Question")


class QuestionSetSubmission(Base):
    """A student's attempt and server-calculated marks for a QuestionSet."""

    __tablename__ = "question_set_submissions"

    classroom_id: Mapped[int | None] = mapped_column(
        ForeignKey("classrooms.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    classroom = relationship("Classroom")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    question_set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("question_sets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    total_marks_possible: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    marks_obtained: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    percentage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="in_progress")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    question_set = relationship("QuestionSet", back_populates="submissions")
    student = relationship("User")
    answers = relationship(
        "QuestionSetAnswer",
        back_populates="submission",
        cascade="all, delete-orphan",
        order_by="QuestionSetAnswer.id",
    )


class QuestionSetAnswer(Base):
    """A student's graded answer for a single question inside a QuestionSetSubmission."""

    __tablename__ = "question_set_answers"
    __table_args__ = (
        UniqueConstraint("submission_id", "question_id", name="uq_submission_question_answer"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    submission_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("question_set_submissions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    selected_option_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("question_options.id", ondelete="RESTRICT"), nullable=False
    )
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    marks_awarded: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    submission = relationship("QuestionSetSubmission", back_populates="answers")
    question = relationship("Question")
    selected_option = relationship("QuestionOption")
