"""
Pydantic schemas for courses, topics, and student enrollments.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CourseCreate(BaseModel):
    """Payload for creating a new course."""

    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class CourseUpdate(BaseModel):
    """Payload for editing an existing course."""

    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class CourseOut(BaseModel):
    """Course summary returned to students and teachers."""

    id: int
    title: str
    description: str | None
    teacher_id: int
    teacher_name: str
    created_at: datetime
    topic_count: int = 0
    is_enrolled: bool = False

    model_config = ConfigDict(from_attributes=True)


class TopicCreate(BaseModel):
    """Payload for creating a topic under a course."""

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
    """Course details with its list of topics."""

    id: int
    title: str
    description: str | None
    teacher_id: int
    teacher_name: str
    created_at: datetime
    is_enrolled: bool = False
    topics: list[TopicOut] = []


class EnrollmentOut(BaseModel):
    """Student enrollment confirmation."""

    id: int
    student_id: int
    course_id: int
    enrolled_at: datetime

    model_config = ConfigDict(from_attributes=True)

