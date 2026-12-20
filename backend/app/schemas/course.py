"""
Pydantic schemas for courses (classrooms), topics, and student enrollment requests.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EnrollmentStatus = Literal["pending", "approved", "rejected"]
EnrollmentStateOrNone = Literal["none", "pending", "approved", "rejected"]


class CourseCreate(BaseModel):
    """Payload for creating a new classroom / course."""

    is_public: bool = False
    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class CourseUpdate(BaseModel):
    """Payload for editing an existing classroom / course."""

    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class CourseOut(BaseModel):
    """Classroom / course summary returned to students and teachers."""

    is_public: bool = False
    id: int
    title: str
    description: str | None
    class_code: str
    teacher_id: int
    teacher_name: str
    created_at: datetime
    topic_count: int = 0
    published_sets_count: int = 0
    is_enrolled: bool = False
    enrollment_status: EnrollmentStateOrNone = "none"
    approved_count: int = 0
    pending_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class TopicCreate(BaseModel):
    """Payload for creating a topic under a classroom."""

    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class TopicUpdate(BaseModel):
    """Payload for editing a topic."""

    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class TopicOut(BaseModel):
    """Topic representation."""

    id: int
    course_id: int
    title: str
    description: str | None
    question_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class CourseDetailOut(BaseModel):
    """Classroom details with its list of topics (topics gated by approval for students)."""

    is_public: bool = False
    id: int
    title: str
    description: str | None
    class_code: str
    teacher_id: int
    teacher_name: str
    created_at: datetime
    is_enrolled: bool = False
    enrollment_status: EnrollmentStateOrNone = "none"
    approved_count: int = 0
    pending_count: int = 0
    topics: list[TopicOut] = []
    assigned_courses: dict[int, str] = Field(default_factory=dict)


class EnrollmentOut(BaseModel):
    """Student enrollment request / approval confirmation."""

    id: int
    student_id: int
    course_id: int
    status: EnrollmentStatus
    enrolled_at: datetime
    reviewed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class EnrollmentDetailOut(BaseModel):
    """Enrollment request record with student and classroom metadata for teachers."""

    id: int
    student_id: int
    student_name: str
    student_email: str
    course_id: int
    course_title: str
    status: EnrollmentStatus
    enrolled_at: datetime
    reviewed_at: datetime | None = None


class EnrollmentReviewRequest(BaseModel):
    """Teacher decision on a pending enrollment request."""

    status: Literal["approved", "rejected"]


class JoinByCodeRequest(BaseModel):
    """Student request to join a classroom using its unique class code."""

    class_code: str = Field(..., min_length=4, max_length=16)
