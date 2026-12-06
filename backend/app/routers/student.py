"""
Student API routes (role='student'):
- Browse available courses
- Enroll in courses (duplicate enrollment prevented)
- View course details and topics
- View quiz attempt history
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Question, QuizSession, StudentMastery
from app.models.user import User
from app.schemas.course import CourseDetailOut, CourseOut, EnrollmentOut, TopicOut
from app.schemas.quiz import QuizHistoryItemOut
from app.services.quiz_engine import parse_assigned_question_ids
from app.services.recommendations import build_student_recommendations
from app.utils.security import require_role, verify_csrf

router = APIRouter(prefix="/api/student", tags=["Student"])


@router.get("/courses", response_model=List[CourseOut])
def list_available_courses(
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> List[CourseOut]:
    """List all courses with enrollment status for the current student."""
    courses = list(
        db.scalars(
            select(Course).options(selectinload(Course.teacher)).order_by(Course.id.asc())
        ).all()
    )
    enrolled_ids = set(
        db.scalars(
            select(Enrollment.course_id).where(Enrollment.student_id == student.id)
        ).all()
    )

    result: List[CourseOut] = []
    for course in courses:
        topic_count = db.scalar(
            select(func.count(Topic.id)).where(Topic.course_id == course.id)
        ) or 0
        result.append(
            CourseOut(
                id=course.id,
                title=course.title,
                description=course.description,
                teacher_id=course.teacher_id,
                teacher_name=course.teacher.full_name,
                created_at=course.created_at,
                topic_count=topic_count,
                is_enrolled=course.id in enrolled_ids,
            )
        )
    return result


@router.post(
    "/courses/{course_id}/enroll",
    response_model=EnrollmentOut,
    status_code=status.HTTP_201_CREATED,
)
def enroll_in_course(
    course_id: int,
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> EnrollmentOut:
    """Enroll the student in a course, preventing duplicate enrollments."""
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    existing = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == course_id,
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are already enrolled in this course",
        )

    enrollment = Enrollment(student_id=student.id, course_id=course_id)
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return EnrollmentOut.model_validate(enrollment)


@router.get("/courses/{course_id}", response_model=CourseDetailOut)
def get_student_course_detail(
    course_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    """View course details and topics for a student."""
    course = db.scalar(
        select(Course).where(Course.id == course_id).options(selectinload(Course.teacher))
    )
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    is_enrolled = (
        db.scalar(
            select(Enrollment.id).where(
                Enrollment.student_id == student.id,
                Enrollment.course_id == course_id,
            )
        )
        is not None
    )

    topics = list(
        db.scalars(select(Topic).where(Topic.course_id == course.id).order_by(Topic.id.asc())).all()
    )
    topic_outs = []
    for topic in topics:
        q_count = db.scalar(
            select(func.count(Question.id)).where(Question.topic_id == topic.id)
        ) or 0
        topic_outs.append(
            TopicOut(
                id=topic.id,
                course_id=topic.course_id,
                title=topic.title,
                description=topic.description,
                question_count=q_count,
            )
        )

    return CourseDetailOut(
        id=course.id,
        title=course.title,
        description=course.description,
        teacher_id=course.teacher_id,
        teacher_name=course.teacher.full_name,
        created_at=course.created_at,
        is_enrolled=is_enrolled,
        topics=topic_outs,
    )


@router.get("/history", response_model=List[QuizHistoryItemOut])
def get_student_quiz_history(
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> List[QuizHistoryItemOut]:
    """Return the authenticated student's quiz session history."""
    sessions = list(
        db.scalars(
            select(QuizSession)
            .where(QuizSession.student_id == student.id)
            .options(
                selectinload(QuizSession.topic).selectinload(Topic.course),
                selectinload(QuizSession.attempts),
            )
            .order_by(QuizSession.started_at.desc())
        ).all()
    )

    history: List[QuizHistoryItemOut] = []
    for sess in sessions:
        assigned = parse_assigned_question_ids(sess.assigned_question_ids)
        total_q = len(assigned) if assigned else len(sess.attempts)
        correct_q = sum(1 for a in sess.attempts if a.is_correct)
        score = round((correct_q / total_q) * 100, 1) if total_q > 0 else 0.0
        history.append(
            QuizHistoryItemOut(
                session_id=sess.id,
                course_title=sess.topic.course.title,
                topic_title=sess.topic.title,
                status=sess.status,
                total_questions=total_q,
                correct_answers=correct_q,
                score_percentage=score,
                started_at=sess.started_at,
                completed_at=sess.completed_at,
            )
        )
    return history


@router.get("/progress")
def get_student_progress(
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    """
    Return genuine BKT topic mastery, accuracy, weak/strong topics,
    and personalised practice recommendations.
    """
    recommendations = build_student_recommendations(db, student.id)
    attempted = [r for r in recommendations if r["total_attempts"] > 0]
    unattempted = [r for r in recommendations if r["total_attempts"] == 0]

    total_attempts = sum(r["total_attempts"] for r in attempted)
    correct_attempts = sum(r["correct_attempts"] for r in attempted)
    accuracy_pct = (
        round((correct_attempts / total_attempts) * 100, 1) if total_attempts > 0 else None
    )
    overall_mastery = (
        round(sum(r["mastery_probability"] for r in attempted) / len(attempted), 4)
        if attempted
        else None
    )

    weak_topics = [r for r in attempted if r["category"] == "weak"]
    moderate_topics = [r for r in attempted if r["category"] == "moderate"]
    strong_topics = [r for r in attempted if r["category"] == "strong"]

    return {
        "overall_mastery": overall_mastery,
        "total_attempts": total_attempts,
        "correct_attempts": correct_attempts,
        "accuracy_percentage": accuracy_pct,
        "attempted_topics_count": len(attempted),
        "unattempted_topics_count": len(unattempted),
        "weak_topics": weak_topics,
        "moderate_topics": moderate_topics,
        "strong_topics": strong_topics,
        "unattempted_topics": unattempted,
        "all_topics": recommendations,
        "top_recommendation": recommendations[0] if recommendations else None,
    }

