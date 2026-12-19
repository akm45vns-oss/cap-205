"""
Student API routes (role='student'):
- Browse / search classrooms (courses)
- Request enrollment by classroom ID or unique class code (pending teacher approval)
- View classroom details and topics (locked until enrollment status == 'approved')
- View quiz attempt history, BKT mastery progress, and unified profile / marks history
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.assessment import QuestionSet, QuestionSetSubmission
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Question, QuizSession
from app.models.user import User
from app.schemas.assessment import ProfileSubmissionItemOut, StudentProfileOut
from app.schemas.course import (
    CourseDetailOut,
    CourseOut,
    EnrollmentOut,
    JoinByCodeRequest,
    TopicOut,
)
from app.schemas.quiz import QuizHistoryItemOut
from app.services.quiz_engine import parse_assigned_question_ids
from app.services.recommendations import build_student_recommendations
from app.utils.security import require_role, verify_csrf

router = APIRouter(prefix="/api/student", tags=["Student"])


def _request_classroom_enrollment(db: Session, student_id: int, course: Course) -> Enrollment:
    """Create a pending enrollment request (or reopen a rejected request)."""
    existing = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course.id,
        )
    )
    if existing:
        if existing.status == "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You are already enrolled in this classroom",
            )
        if existing.status == "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Your enrollment request is already pending teacher approval",
            )
        # Allow re-requesting after rejection
        existing.status = "pending"
        existing.reviewed_at = None
        existing.reviewed_by = None
        db.commit()
        db.refresh(existing)
        return existing

    enrollment = Enrollment(student_id=student_id, course_id=course.id, status="pending")
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return enrollment


@router.get("/courses", response_model=List[CourseOut])
def list_available_courses(
    q: str | None = Query(default=None, max_length=120),
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> List[CourseOut]:
    """List/search classrooms with the student's current enrollment status."""
    stmt = select(Course).options(selectinload(Course.teacher)).order_by(Course.id.asc())
    if q and q.strip():
        needle = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Course.title.ilike(needle),
                Course.description.ilike(needle),
                Course.class_code.ilike(needle),
            )
        )
    courses = list(db.scalars(stmt).all())

    enr_rows = list(
        db.scalars(select(Enrollment).where(Enrollment.student_id == student.id)).all()
    )
    status_by_course = {row.course_id: row.status for row in enr_rows}

    result: List[CourseOut] = []
    for course in courses:
        topic_count = db.scalar(
            select(func.count(Topic.id)).where(Topic.course_id == course.id)
        ) or 0
        enr_status = status_by_course.get(course.id, "none")
        is_approved = enr_status == "approved"
        result.append(
            CourseOut(
                id=course.id,
                title=course.title,
                description=course.description,
                class_code=course.class_code if is_approved else "",
                teacher_id=course.teacher_id,
                teacher_name=course.teacher.full_name,
                created_at=course.created_at,
                topic_count=topic_count,
                is_enrolled=is_approved,
                enrollment_status=enr_status,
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
    """Submit a pending enrollment request for a classroom (requires teacher approval)."""
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    enrollment = _request_classroom_enrollment(db, student.id, course)
    return EnrollmentOut.model_validate(enrollment)


@router.post(
    "/courses/{course_id}/request-enrollment",
    response_model=EnrollmentOut,
    status_code=status.HTTP_201_CREATED,
)
def request_course_enrollment(
    course_id: int,
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> EnrollmentOut:
    """Explicit alias to send a pending enrollment request for a classroom."""
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    enrollment = _request_classroom_enrollment(db, student.id, course)
    return EnrollmentOut.model_validate(enrollment)


@router.post(
    "/classrooms/join-by-code",
    response_model=EnrollmentOut,
    status_code=status.HTTP_201_CREATED,
)
def join_classroom_by_code(
    payload: JoinByCodeRequest,
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> EnrollmentOut:
    """Find a classroom by unique class code and submit a pending enrollment request."""
    code = payload.class_code.strip().upper()
    course = db.scalar(select(Course).where(Course.class_code == code))
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No classroom found with code '{code}'",
        )
    enrollment = _request_classroom_enrollment(db, student.id, course)
    return EnrollmentOut.model_validate(enrollment)


@router.get("/courses/{course_id}", response_model=CourseDetailOut)
def get_student_course_detail(
    course_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    """
    View classroom metadata. Topics and class code are returned ONLY after
    teacher approval (enrollment.status == 'approved').
    """
    course = db.scalar(
        select(Course).where(Course.id == course_id).options(selectinload(Course.teacher))
    )
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")

    enrollment = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == course_id,
        )
    )
    enr_status = enrollment.status if enrollment else "none"
    is_approved = enr_status == "approved"

    topic_outs: list[TopicOut] = []
    if is_approved:
        topics = list(
            db.scalars(
                select(Topic).where(Topic.course_id == course.id).order_by(Topic.id.asc())
            ).all()
        )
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
        class_code=course.class_code if is_approved else "",
        teacher_id=course.teacher_id,
        teacher_name=course.teacher.full_name,
        created_at=course.created_at,
        is_enrolled=is_approved,
        enrollment_status=enr_status,
        topics=topic_outs,
    )


@router.get("/history", response_model=List[QuizHistoryItemOut])
def get_student_quiz_history(
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> List[QuizHistoryItemOut]:
    """Return the authenticated student's adaptive quiz session history."""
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
    and personalised practice recommendations for approved classrooms.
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


@router.get("/profile", response_model=StudentProfileOut)
def get_student_profile(
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """
    Return student profile summary and unified marks history across both
    classroom question sets and adaptive practice quizzes.
    """
    approved_count = db.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.student_id == student.id,
            Enrollment.status == "approved",
        )
    ) or 0
    pending_count = db.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.student_id == student.id,
            Enrollment.status == "pending",
        )
    ) or 0

    submissions = list(
        db.scalars(
            select(QuestionSetSubmission)
            .where(QuestionSetSubmission.student_id == student.id)
            .options(
                selectinload(QuestionSetSubmission.question_set).selectinload(
                    QuestionSet.course
                )
            )
            .order_by(QuestionSetSubmission.started_at.desc())
        ).all()
    )

    quiz_sessions = list(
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

    history: list[ProfileSubmissionItemOut] = []
    submitted_sets = [s for s in submissions if s.status == "submitted"]
    total_marks_earned = sum(s.marks_obtained for s in submitted_sets)
    total_marks_possible = sum(s.total_marks_possible for s in submitted_sets)

    for sub in submissions:
        history.append(
            ProfileSubmissionItemOut(
                kind="question_set",
                record_id=sub.id,
                course_title=sub.question_set.course.title,
                title=sub.question_set.title,
                marks_obtained=round(sub.marks_obtained, 2),
                total_marks_possible=round(sub.total_marks_possible, 2),
                percentage=round(sub.percentage, 1),
                status=sub.status,
                date=sub.submitted_at or sub.started_at,
                result_url=(
                    f"/student/assessment.html?submission_id={sub.id}"
                    if sub.status == "submitted"
                    else f"/student/assessment.html?submission_id={sub.id}"
                ),
            )
        )

    for sess in quiz_sessions:
        assigned = parse_assigned_question_ids(sess.assigned_question_ids)
        total_q = float(len(assigned) if assigned else len(sess.attempts))
        correct_q = float(sum(1 for a in sess.attempts if a.is_correct))
        pct = round((correct_q / total_q) * 100, 1) if total_q > 0 else 0.0
        history.append(
            ProfileSubmissionItemOut(
                kind="adaptive_quiz",
                record_id=sess.id,
                course_title=sess.topic.course.title,
                title=f"Adaptive Quiz: {sess.topic.title}",
                marks_obtained=correct_q,
                total_marks_possible=total_q,
                percentage=pct,
                status=sess.status,
                date=sess.completed_at or sess.started_at,
                result_url=(
                    f"/student/results.html?session_id={sess.id}"
                    if sess.status == "completed"
                    else f"/student/quiz.html?session_id={sess.id}"
                ),
            )
        )

    history.sort(key=lambda item: item.date, reverse=True)
    avg_pct = (
        round((total_marks_earned / total_marks_possible) * 100, 1)
        if total_marks_possible > 0
        else None
    )

    return StudentProfileOut(
        id=student.id,
        full_name=student.full_name,
        email=student.email,
        role=student.role,
        created_at=student.created_at,
        approved_classrooms_count=approved_count,
        pending_requests_count=pending_count,
        total_sets_attempted=len(submitted_sets),
        total_adaptive_quizzes=len(quiz_sessions),
        total_marks_earned=round(total_marks_earned, 2),
        total_marks_possible=round(total_marks_possible, 2),
        average_percentage=avg_pct,
        history=history,
    )
