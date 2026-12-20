"""
Administrator routes (protected by role='admin'):
- GET   /api/admin/users
- PATCH /api/admin/users/{user_id}/status
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.course import Classroom, Course
from app.models.quiz import Question
from app.models.user import User
from app.schemas.auth import AdminUsersSummary, UserOut, UserStatusUpdate
from app.utils.security import require_role, verify_csrf

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/users", response_model=AdminUsersSummary)
def list_users(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> AdminUsersSummary:
    """Return all registered users, role counts, and course/question totals."""
    users = list(db.scalars(select(User).order_by(User.id.asc())).all())
    student_count = sum(1 for u in users if u.role == "student")
    teacher_count = sum(1 for u in users if u.role == "teacher")
    admin_count = sum(1 for u in users if u.role == "admin")
    total_courses = db.scalar(select(func.count(Course.id)).where(Course.is_public.is_(True))) or 0
    total_questions = db.scalar(select(func.count(Question.id))) or 0

    return AdminUsersSummary(
        total_users=len(users),
        student_count=student_count,
        teacher_count=teacher_count,
        admin_count=admin_count,
        total_courses=total_courses,
        total_classrooms=db.scalar(select(func.count(Classroom.id))) or 0,
        total_questions=total_questions,
        users=[UserOut.model_validate(u) for u in users],
    )


@router.patch("/users/{user_id}/status", response_model=UserOut)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    admin_user: User = Depends(require_role("admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> UserOut:
    """Activate or deactivate a user account."""
    target_user = db.get(User, user_id)
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if target_user.id == admin_user.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own administrator account",
        )

    target_user.is_active = payload.is_active
    db.commit()
    db.refresh(target_user)
    return UserOut.model_validate(target_user)
