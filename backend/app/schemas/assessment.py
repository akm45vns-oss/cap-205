"""
Pydantic schemas for Classroom Question Sets, Items, Submissions, Marks, and Student Profile.
"""

from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.quiz import (
    DifficultyLevel,
    QuestionOptionIn,
    QuestionOptionStudentOut,
    QuestionOptionTeacherOut,
)


class QuestionSetCreate(BaseModel):
    """Payload to create a draft question set inside a classroom."""

    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class QuestionSetUpdate(BaseModel):
    """Payload to edit a question set's metadata."""

    title: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)


class QuestionSetPublishRequest(BaseModel):
    """Toggle publish state for a question set."""

    is_published: bool


class InlineQuestionCreate(BaseModel):
    """Optional inline 4-option MCQ created directly while adding to a question set."""

    topic_id: int | None = None
    question_text: str = Field(..., min_length=5, max_length=1000)
    difficulty: DifficultyLevel = "medium"
    explanation: str = Field(default="", max_length=1500)
    options: List[QuestionOptionIn]

    @model_validator(mode="after")
    def validate_four_options_one_correct(self) -> "InlineQuestionCreate":
        if len(self.options) != 4:
            raise ValueError("Each MCQ must contain exactly 4 options")
        correct_count = sum(1 for opt in self.options if opt.is_correct)
        if correct_count != 1:
            raise ValueError("Each MCQ must have exactly 1 correct answer")
        return self


class QuestionSetItemCreate(BaseModel):
    """
    Add a question to a QuestionSet with explicit marks.
    Provide EITHER existing `question_id` OR `new_question`.
    """

    question_id: int | None = None
    new_question: InlineQuestionCreate | None = None
    marks: float = Field(default=1.0, gt=0, le=100)
    order_index: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_source(self) -> "QuestionSetItemCreate":
        if (self.question_id is None) == (self.new_question is None):
            raise ValueError("Provide either question_id or new_question (not both)")
        return self


class QuestionSetItemUpdate(BaseModel):
    """Update marks or display order of a question set item."""

    marks: float = Field(..., gt=0, le=100)
    order_index: int | None = Field(default=None, ge=0)


class QuestionSetItemTeacherOut(BaseModel):
    """Teacher view of a question set item (includes correct option)."""

    id: int
    question_id: int
    question_text: str
    difficulty: str
    explanation: str
    marks: float
    order_index: int
    options: List[QuestionOptionTeacherOut]


class QuestionSetTeacherOut(BaseModel):
    """Teacher view of a question set summary."""

    id: int
    course_id: int
    course_title: str
    title: str
    description: str | None
    is_published: bool
    question_count: int
    total_marks: float
    submission_count: int
    created_at: datetime
    updated_at: datetime


class QuestionSetTeacherDetailOut(QuestionSetTeacherOut):
    """Teacher view of a question set including all items and options."""

    items: List[QuestionSetItemTeacherOut] = []


class QuestionSetStudentSummaryOut(BaseModel):
    """An available set with progress for just the current practice context."""

    course_title: str

    id: int
    course_id: int
    title: str
    description: str | None
    question_count: int
    total_marks: float
    attempts_count: int = 0
    best_marks: float | None = None
    best_percentage: float | None = None
    latest_submission_id: int | None = None
    latest_status: str | None = None


class QuestionSetItemStudentOut(BaseModel):
    """Student view of a question inside an active submission (NO is_correct/explanation)."""

    question_id: int
    question_text: str
    marks: float
    order_index: int
    options: List[QuestionOptionStudentOut]


class SubmissionStartOut(BaseModel):
    """Active question set submission sent to the student."""

    classroom_id: int | None = Field(default=None, gt=0)
    submission_id: int
    question_set_id: int
    question_set_title: str
    course_id: int
    course_title: str
    total_marks_possible: float
    status: Literal["in_progress", "submitted"]
    started_at: datetime
    questions: List[QuestionSetItemStudentOut]


class AnswerChoiceInput(BaseModel):
    """Single selected option inside a submitted assessment."""

    question_id: int
    selected_option_id: int


class SubmissionSubmitRequest(BaseModel):
    """Full submission payload for grading a QuestionSetSubmission."""

    answers: List[AnswerChoiceInput] = Field(..., min_length=1)


class GradedAnswerOut(BaseModel):
    """Per-question grading feedback shown after submission."""

    question_id: int
    question_text: str
    marks_possible: float
    marks_awarded: float
    is_correct: bool
    selected_option_text: str
    correct_option_text: str
    explanation: str


class SubmissionResultOut(BaseModel):
    """Server-graded submission result and marks breakdown."""

    classroom_id: int | None = Field(default=None, gt=0)
    submission_id: int
    question_set_id: int
    question_set_title: str
    course_id: int
    course_title: str
    student_id: int
    student_name: str
    total_marks_possible: float
    marks_obtained: float
    percentage: float
    status: str
    started_at: datetime
    submitted_at: datetime | None
    answers: List[GradedAnswerOut] = []


class ProfileSubmissionItemOut(BaseModel):
    """Unified attempt entry displayed on the student profile marks history."""

    classroom_id: int | None = Field(default=None, gt=0)
    kind: Literal["question_set", "adaptive_quiz"]
    record_id: int
    course_title: str
    title: str
    marks_obtained: float
    total_marks_possible: float
    percentage: float
    status: str
    date: datetime
    result_url: str


class StudentProfileOut(BaseModel):
    """Student profile summary and marks history."""

    id: int
    full_name: str
    email: str
    role: str
    created_at: datetime
    approved_classrooms_count: int
    pending_requests_count: int
    total_sets_attempted: int
    total_adaptive_quizzes: int
    total_marks_earned: float
    total_marks_possible: float
    average_percentage: float | None
    history: List[ProfileSubmissionItemOut] = []
