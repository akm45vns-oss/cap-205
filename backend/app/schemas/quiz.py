"""
Pydantic schemas for questions, options, quiz sessions, attempts, and results.
"""

from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


DifficultyLevel = Literal["easy", "medium", "hard"]


class QuestionOptionIn(BaseModel):
    """Option input when a teacher creates or updates an MCQ."""

    option_text: str = Field(..., min_length=1, max_length=500)
    is_correct: bool = False


class QuestionCreate(BaseModel):
    """Payload for adding a 4-option MCQ to a topic."""

    topic_id: int
    question_text: str = Field(..., min_length=5, max_length=2000)
    difficulty: DifficultyLevel
    explanation: str = Field(..., min_length=3, max_length=2000)
    options: List[QuestionOptionIn]

    @model_validator(mode="after")
    def validate_four_options_one_correct(self) -> "QuestionCreate":
        if len(self.options) != 4:
            raise ValueError("Each MCQ must have exactly 4 options.")
        correct_count = sum(1 for opt in self.options if opt.is_correct)
        if correct_count != 1:
            raise ValueError("Each MCQ must have exactly 1 correct option.")
        return self


class QuestionUpdate(BaseModel):
    """Payload for updating an existing MCQ and its options."""

    question_text: str = Field(..., min_length=5, max_length=2000)
    difficulty: DifficultyLevel
    explanation: str = Field(..., min_length=3, max_length=2000)
    options: List[QuestionOptionIn]

    @model_validator(mode="after")
    def validate_four_options_one_correct(self) -> "QuestionUpdate":
        if len(self.options) != 4:
            raise ValueError("Each MCQ must have exactly 4 options.")
        correct_count = sum(1 for opt in self.options if opt.is_correct)
        if correct_count != 1:
            raise ValueError("Each MCQ must have exactly 1 correct option.")
        return self


class QuestionOptionTeacherOut(BaseModel):
    """Option view for teachers (includes is_correct)."""

    id: int
    option_text: str
    is_correct: bool

    model_config = ConfigDict(from_attributes=True)


class QuestionTeacherOut(BaseModel):
    """Question view for teachers."""

    id: int
    topic_id: int
    topic_title: str
    course_id: int
    course_title: str
    question_text: str
    difficulty: DifficultyLevel
    explanation: str
    created_at: datetime
    options: List[QuestionOptionTeacherOut]


class QuestionOptionStudentOut(BaseModel):
    """Option view for students during an active quiz (NO is_correct exposed)."""

    id: int
    option_text: str

    model_config = ConfigDict(from_attributes=True)


class QuestionStudentOut(BaseModel):
    """Question view for students during an active quiz (NO answer/explanation)."""

    id: int
    topic_id: int
    question_text: str
    difficulty: DifficultyLevel
    options: List[QuestionOptionStudentOut]


class QuizStartRequest(BaseModel):
    """Request to start a quiz session for a topic."""

    classroom_id: int | None = Field(default=None, gt=0)
    topic_id: int


class QuizSessionStateOut(BaseModel):
    """Current state of an active or completed quiz session."""

    classroom_id: int | None = Field(default=None, gt=0)
    session_id: int
    topic_id: int
    topic_title: str
    course_id: int
    course_title: str
    status: str
    total_questions: int
    answered_count: int
    current_question_number: int
    current_mastery: float = 0.20
    current_question: QuestionStudentOut | None = None


class AnswerSubmitRequest(BaseModel):
    """Student's answer submission for a single question in a session."""

    question_id: int
    selected_option_id: int
    response_time_seconds: int = Field(default=0, ge=0, le=3600)


class AnswerFeedbackOut(BaseModel):
    """Immediate feedback returned after backend answer validation and BKT update."""

    question_id: int
    selected_option_id: int
    is_correct: bool
    correct_option_id: int
    correct_option_text: str
    explanation: str
    answered_count: int
    total_questions: int
    session_completed: bool
    mastery_before: float
    mastery_after: float
    mastery_change: float
    next_difficulty: str
    recommendation_reason: str


class AttemptResultItemOut(BaseModel):
    """Per-question breakdown on the completed quiz results page."""

    question_id: int
    question_text: str
    difficulty: str
    selected_option_text: str
    correct_option_text: str
    is_correct: bool
    explanation: str
    response_time_seconds: int
    mastery_before: float | None = None
    mastery_after: float | None = None


class QuizResultOut(BaseModel):
    """Summary and breakdown of a completed quiz session."""

    classroom_id: int | None = Field(default=None, gt=0)
    session_id: int
    topic_id: int
    topic_title: str
    course_title: str
    status: str
    started_at: datetime
    completed_at: datetime | None
    total_questions: int
    correct_answers: int
    score_percentage: float
    mastery_before_quiz: float | None = None
    mastery_after_quiz: float | None = None
    mastery_change: float | None = None
    recommended_next_difficulty: str = "easy"
    recommended_next_activity: str = ""
    attempts: List[AttemptResultItemOut]


class QuizHistoryItemOut(BaseModel):
    """Row in a student's quiz history list."""

    classroom_id: int | None = Field(default=None, gt=0)
    session_id: int
    course_title: str
    topic_title: str
    status: str
    total_questions: int
    correct_answers: int
    score_percentage: float
    started_at: datetime
    completed_at: datetime | None
