"""
Authentication routes:
- POST /api/auth/register (public student registration only)
- POST /api/auth/login
- POST /api/auth/logout
- GET  /api/auth/me
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserOut
from app.utils.security import (
    ROLE_REDIRECT_MAP,
    clear_auth_cookies,
    create_access_token,
    get_current_user,
    hash_password,
    set_auth_cookies,
    verify_csrf,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _register_user_with_role(
    payload: RegisterRequest,
    role: str,
    response: Response,
    db: Session,
) -> AuthResponse:
    """Shared registration helper with server-enforced role."""
    normalized_email = payload.email.strip().lower()
    existing_user = db.scalar(select(User).where(User.email == normalized_email))
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    new_user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role=role,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(new_user.id, new_user.role)
    set_auth_cookies(response, token)

    label = "Teacher" if role == "teacher" else "Student"
    return AuthResponse(
        message=f"{label} registration successful",
        user=UserOut.model_validate(new_user),
        redirect_url=ROLE_REDIRECT_MAP[role],
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_student(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """
    Public registration endpoint (backward compatible: always assigns 'student').
    """
    return _register_user_with_role(payload, "student", response, db)


@router.post("/register/student", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_student_explicit(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Register a new student account."""
    return _register_user_with_role(payload, "student", response, db)


@router.post("/register/teacher", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_teacher(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Register a new teacher account (never grants admin privileges)."""
    return _register_user_with_role(payload, "teacher", response, db)


@router.post("/login", response_model=AuthResponse)
def login_user(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Authenticate user by email and password, then issue HTTP-only JWT cookie."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact an administrator.",
        )

    token = create_access_token(user.id, user.role)
    set_auth_cookies(response, token)

    return AuthResponse(
        message="Login successful",
        user=UserOut.model_validate(user),
        redirect_url=ROLE_REDIRECT_MAP.get(user.role, "/"),
    )


@router.post("/logout")
def logout_user(
    response: Response,
    _csrf_ok: None = Depends(verify_csrf),
) -> dict:
    """Clear authentication and CSRF cookies."""
    clear_auth_cookies(response)
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the currently authenticated user's profile."""
    return UserOut.model_validate(current_user)

