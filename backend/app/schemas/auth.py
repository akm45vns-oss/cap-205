"""
Pydantic request and response schemas for authentication and user management.
"""

import re
from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


UserRole = Literal["student", "teacher", "admin"]
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email_format(value: str) -> str:
    """Normalize and validate basic email syntax (supports .test dev domains)."""
    normalized = value.strip().lower()
    if not EMAIL_PATTERN.match(normalized):
        raise ValueError("Please enter a valid email address")
    return normalized


class RegisterRequest(BaseModel):
    """Public student registration payload (role is always 'student' server-side)."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_format(v)


class LoginRequest(BaseModel):
    """Email and password login payload."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_format(v)


class UserOut(BaseModel):
    """Safe user representation (never exposes password_hash)."""

    id: int
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    """Response returned on successful login or registration."""

    message: str
    user: UserOut
    redirect_url: str


class AdminUsersSummary(BaseModel):
    """Admin dashboard summary counts and user list."""

    total_users: int
    student_count: int
    teacher_count: int
    admin_count: int
    total_courses: int = 0
    total_classrooms: int = 0
    total_questions: int = 0
    users: List[UserOut]


class UserStatusUpdate(BaseModel):
    """Admin payload to activate or deactivate an account."""

    is_active: bool
