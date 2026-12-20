"""
Classroom Management, Enrollment Approval, Question Sets, Submissions,
and Classroom Analytics API routes.
"""

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.assessment import (
    QuestionSet,
    QuestionSetAnswer,
    QuestionSetItem,
    QuestionSetSubmission,
)
from app.models.course import Course, Enrollment, Topic, generate_class_code
from app.models.quiz import Question, QuestionOption, QuizSession
from app.services.classrooms import practice_context, require_classroom, visible_sets
from app.models.user import User
from app.schemas.assessment import (
    GradedAnswerOut,
    QuestionSetCreate,
    QuestionSetItemCreate,
    QuestionSetItemStudentOut,
    QuestionSetItemTeacherOut,
    QuestionSetItemUpdate,
    QuestionSetPublishRequest,
    QuestionSetStudentSummaryOut,
    QuestionSetTeacherDetailOut,
    QuestionSetTeacherOut,
    QuestionSetUpdate,
    SubmissionResultOut,
    SubmissionStartOut,
    SubmissionSubmitRequest,
)
from app.schemas.course import EnrollmentDetailOut, EnrollmentReviewRequest
from app.schemas.quiz import QuestionOptionStudentOut, QuestionOptionTeacherOut
from app.utils.security import require_role, verify_csrf

router = APIRouter(prefix="/api", tags=["Classrooms & Assessments"])


def _get_owned_course(db: Session, course_id: int, teacher_id: int) -> Course:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if course.teacher_id != teacher_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own classrooms",
        )
    return course


def _get_owned_set(db: Session, set_id: int, teacher_id: int) -> QuestionSet:
    qset = db.scalar(
        select(QuestionSet)
        .where(QuestionSet.id == set_id)
        .options(
            selectinload(QuestionSet.course),
            selectinload(QuestionSet.items)
            .selectinload(QuestionSetItem.question)
            .selectinload(Question.options),
        )
    )
    if not qset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question set not found")
    if qset.course.teacher_id != teacher_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage question sets in your own classrooms",
        )
    return qset


def _check_active_submission(db: Session, sub: QuestionSetSubmission) -> None:
    qset = sub.question_set
    practice_context(db, sub.student_id, qset.course, sub.classroom_id, qset.id)
    if not qset.is_published:
        raise HTTPException(403, "This set is no longer published")


def _get_or_create_general_topic(db: Session, course_id: int) -> Topic:
    topic = db.scalar(
        select(Topic).where(Topic.course_id == course_id, Topic.title == "General")
    )
    if topic:
        return topic
    topic = Topic(
        course_id=course_id,
        title="General",
        description="Classroom assessment questions.",
    )
    db.add(topic)
    db.flush()
    return topic


def _serialize_set_summary(db: Session, qset: QuestionSet) -> QuestionSetTeacherOut:
    total_marks = sum(item.marks for item in qset.items)
    sub_count = db.scalar(
        select(func.count(QuestionSetSubmission.id)).where(
            QuestionSetSubmission.question_set_id == qset.id,
            QuestionSetSubmission.classroom_id == qset.course_id,
            QuestionSetSubmission.student_id.in_(select(Enrollment.student_id).where(
                Enrollment.course_id == qset.course_id, Enrollment.status == "approved"
            )),
            QuestionSetSubmission.status == "submitted",
        )
    ) or 0
    return QuestionSetTeacherOut(
        id=qset.id,
        course_id=qset.course_id,
        course_title=qset.course.title,
        title=qset.title,
        description=qset.description,
        is_published=qset.is_published,
        question_count=len(qset.items),
        total_marks=round(float(total_marks), 2),
        submission_count=sub_count,
        created_at=qset.created_at,
        updated_at=qset.updated_at,
    )


def _serialize_set_detail(db: Session, qset: QuestionSet) -> QuestionSetTeacherDetailOut:
    base = _serialize_set_summary(db, qset)
    items_out = [
        QuestionSetItemTeacherOut(
            id=item.id,
            question_id=item.question_id,
            question_text=item.question.question_text,
            difficulty=item.question.difficulty,
            explanation=item.question.explanation,
            marks=item.marks,
            order_index=item.order_index,
            options=[
                QuestionOptionTeacherOut.model_validate(opt) for opt in item.question.options
            ],
        )
        for item in qset.items
    ]
    return QuestionSetTeacherDetailOut(**base.model_dump(), items=items_out)


def _serialize_submission_result(
    db: Session, submission: QuestionSetSubmission
) -> SubmissionResultOut:
    answers_out: list[GradedAnswerOut] = []
    item_marks = {item.question_id: item.marks for item in submission.question_set.items}
    for ans in submission.answers:
        correct_opt = next((o for o in ans.question.options if o.is_correct), None)
        answers_out.append(
            GradedAnswerOut(
                question_id=ans.question_id,
                question_text=ans.question.question_text,
                marks_possible=float(item_marks.get(ans.question_id, ans.marks_awarded)),
                marks_awarded=float(ans.marks_awarded),
                is_correct=ans.is_correct,
                selected_option_text=ans.selected_option.option_text,
                correct_option_text=correct_opt.option_text if correct_opt else "",
                explanation=ans.question.explanation,
            )
        )
    return SubmissionResultOut(
        classroom_id=submission.classroom_id,
        submission_id=submission.id,
        question_set_id=submission.question_set_id,
        question_set_title=submission.question_set.title,
        course_id=submission.question_set.course_id,
        course_title=submission.question_set.course.title,
        student_id=submission.student_id,
        student_name=submission.student.full_name,
        total_marks_possible=round(float(submission.total_marks_possible), 2),
        marks_obtained=round(float(submission.marks_obtained), 2),
        percentage=round(float(submission.percentage), 1),
        status=submission.status,
        started_at=submission.started_at,
        submitted_at=submission.submitted_at,
        answers=answers_out,
    )


# ============================================================================
# TEACHER: Class Codes & Enrollment Approval
# ============================================================================


@router.post("/teacher/courses/{course_id}/regenerate-code")
def regenerate_class_code(
    course_id: int,
    teacher: User = Depends(require_role("teacher")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict:
    """Rotate a classroom's unique join code."""
    course = _get_owned_course(db, course_id, teacher.id)
    require_classroom(db, course)
    new_code = generate_class_code()
    while db.scalar(select(Course.id).where(Course.class_code == new_code)):
        new_code = generate_class_code()
    course.class_code = new_code
    db.commit()
    return {"course_id": course.id, "class_code": course.class_code}


@router.get(
    "/teacher/courses/{course_id}/enrollments",
    response_model=List[EnrollmentDetailOut],
)
def list_classroom_enrollments(
    course_id: int,
    status_filter: str | None = Query(default=None, alias="status"),
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> List[EnrollmentDetailOut]:
    """List pending, approved, or rejected enrollment requests for a teacher's classroom."""
    course = _get_owned_course(db, course_id, teacher.id)
    require_classroom(db, course)
    stmt = (
        select(Enrollment)
        .where(Enrollment.course_id == course.id)
        .options(selectinload(Enrollment.student))
        .order_by(Enrollment.enrolled_at.desc())
    )
    if status_filter in ("pending", "approved", "rejected"):
        stmt = stmt.where(Enrollment.status == status_filter)
    rows = list(db.scalars(stmt).all())
    return [
        EnrollmentDetailOut(
            id=row.id,
            student_id=row.student_id,
            student_name=row.student.full_name,
            student_email=row.student.email,
            course_id=row.course_id,
            course_title=course.title,
            status=row.status,
            enrolled_at=row.enrolled_at,
            reviewed_at=row.reviewed_at,
        )
        for row in rows
    ]


@router.patch(
    "/teacher/enrollments/{enrollment_id}",
    response_model=EnrollmentDetailOut,
)
def review_enrollment_request(
    enrollment_id: int,
    payload: EnrollmentReviewRequest,
    teacher: User = Depends(require_role("teacher")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> EnrollmentDetailOut:
    """Approve or reject a student enrollment request for a teacher-owned classroom."""
    enr = db.scalar(
        select(Enrollment)
        .where(Enrollment.id == enrollment_id)
        .options(selectinload(Enrollment.course), selectinload(Enrollment.student))
    )
    if not enr:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment request not found"
        )
    require_classroom(db, enr.course)
    if enr.course.teacher_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage enrollments for your own classrooms",
        )

    enr.status = payload.status
    enr.reviewed_at = datetime.now(timezone.utc)
    enr.reviewed_by = teacher.id
    db.commit()
    db.refresh(enr)

    return EnrollmentDetailOut(
        id=enr.id,
        student_id=enr.student_id,
        student_name=enr.student.full_name,
        student_email=enr.student.email,
        course_id=enr.course_id,
        course_title=enr.course.title,
        status=enr.status,
        enrolled_at=enr.enrolled_at,
        reviewed_at=enr.reviewed_at,
    )


# ============================================================================
# TEACHER: Question Sets CRUD & Publishing
# ============================================================================


@router.get(
    "/teacher/courses/{course_id}/question-sets",
    response_model=List[QuestionSetTeacherOut],
)
def list_teacher_question_sets(
    course_id: int,
    teacher: User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db),
) -> List[QuestionSetTeacherOut]:
    course = _get_owned_course(db, course_id, teacher.id)
    sets = list(
        db.scalars(
            select(QuestionSet)
            .where(QuestionSet.course_id == course.id)
            .options(selectinload(QuestionSet.course), selectinload(QuestionSet.items))
            .order_by(QuestionSet.id.desc())
        ).all()
    )
    return [_serialize_set_summary(db, qs) for qs in sets]


@router.post(
    "/teacher/courses/{course_id}/question-sets",
    response_model=QuestionSetTeacherDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def create_question_set(
    course_id: int,
    payload: QuestionSetCreate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionSetTeacherDetailOut:
    course = _get_owned_course(db, course_id, teacher.id)
    qset = QuestionSet(
        course_id=course.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        is_published=False,
        created_by=teacher.id,
    )
    db.add(qset)
    db.commit()
    loaded = _get_owned_set(db, qset.id, teacher.id)
    return _serialize_set_detail(db, loaded)


@router.get(
    "/teacher/question-sets/{set_id}",
    response_model=QuestionSetTeacherDetailOut,
)
def get_teacher_question_set_detail(
    set_id: int,
    teacher: User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db),
) -> QuestionSetTeacherDetailOut:
    qset = _get_owned_set(db, set_id, teacher.id)
    return _serialize_set_detail(db, qset)


@router.put(
    "/teacher/question-sets/{set_id}",
    response_model=QuestionSetTeacherDetailOut,
)
def update_question_set(
    set_id: int,
    payload: QuestionSetUpdate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionSetTeacherDetailOut:
    qset = _get_owned_set(db, set_id, teacher.id)
    qset.title = payload.title.strip()
    qset.description = payload.description.strip() if payload.description else None
    db.commit()
    return _serialize_set_detail(db, _get_owned_set(db, set_id, teacher.id))


@router.patch(
    "/teacher/question-sets/{set_id}/publish",
    response_model=QuestionSetTeacherDetailOut,
)
def publish_question_set(
    set_id: int,
    payload: QuestionSetPublishRequest,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionSetTeacherDetailOut:
    qset = _get_owned_set(db, set_id, teacher.id)
    if payload.is_published and len(qset.items) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add at least one question before publishing this question set",
        )
    qset.is_published = payload.is_published
    db.commit()
    return _serialize_set_detail(db, _get_owned_set(db, set_id, teacher.id))


@router.post(
    "/teacher/question-sets/{set_id}/questions",
    response_model=QuestionSetTeacherDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def add_question_to_set(
    set_id: int,
    payload: QuestionSetItemCreate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionSetTeacherDetailOut:
    qset = _get_owned_set(db, set_id, teacher.id)

    if payload.question_id is not None:
        question = db.scalar(
            select(Question)
            .where(Question.id == payload.question_id)
            .options(selectinload(Question.topic).selectinload(Topic.course))
        )
        if not question:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")
        if question.topic.course.teacher_id != teacher.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only attach questions from your own classrooms",
            )
        target_question_id = question.id
    else:
        assert payload.new_question is not None
        nq = payload.new_question
        if nq.topic_id is not None:
            topic = db.get(Topic, nq.topic_id)
            if not topic or topic.course_id != qset.course_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Topic does not belong to this classroom",
                )
        else:
            topic = _get_or_create_general_topic(db, qset.course_id)

        new_q = Question(
            topic_id=topic.id,
            question_text=nq.question_text.strip(),
            difficulty=nq.difficulty,
            explanation=nq.explanation.strip() or "Graded classroom question.",
        )
        for opt in nq.options:
            new_q.options.append(
                QuestionOption(option_text=opt.option_text.strip(), is_correct=opt.is_correct)
            )
        db.add(new_q)
        db.flush()
        target_question_id = new_q.id

    next_order = (
        payload.order_index
        if payload.order_index is not None
        else len(qset.items)
    )
    item = QuestionSetItem(
        question_set_id=qset.id,
        question_id=target_question_id,
        marks=payload.marks,
        order_index=next_order,
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This question is already included in the question set",
        ) from exc

    return _serialize_set_detail(db, _get_owned_set(db, set_id, teacher.id))


@router.put(
    "/teacher/question-sets/{set_id}/questions/{item_id}",
    response_model=QuestionSetTeacherDetailOut,
)
def update_question_set_item(
    set_id: int,
    item_id: int,
    payload: QuestionSetItemUpdate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionSetTeacherDetailOut:
    qset = _get_owned_set(db, set_id, teacher.id)
    item = next((i for i in qset.items if i.id == item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    item.marks = payload.marks
    if payload.order_index is not None:
        item.order_index = payload.order_index
    db.commit()
    return _serialize_set_detail(db, _get_owned_set(db, set_id, teacher.id))


@router.delete(
    "/teacher/question-sets/{set_id}/questions/{item_id}",
    response_model=QuestionSetTeacherDetailOut,
)
def remove_question_set_item(
    set_id: int,
    item_id: int,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionSetTeacherDetailOut:
    qset = _get_owned_set(db, set_id, teacher.id)
    item = next((i for i in qset.items if i.id == item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    used = db.scalar(
        select(func.count(QuestionSetSubmission.id)).where(
            QuestionSetSubmission.question_set_id == qset.id,
            QuestionSetSubmission.status == "submitted",
        )
    ) or 0
    if used > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot remove questions from a question set that already has submissions",
        )

    db.delete(item)
    db.commit()
    return _serialize_set_detail(db, _get_owned_set(db, set_id, teacher.id))


# ============================================================================
# TEACHER: Per-Classroom Performance Analytics
# ============================================================================


@router.get("/teacher/courses/{course_id}/analytics")
def get_classroom_analytics(
    course_id: int,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> dict:
    """Return enrolled students, attempted question sets, scores, and class metrics."""
    course = _get_owned_course(db, course_id, teacher.id)

    require_classroom(db, course)
    approved_enrs = list(
        db.scalars(
            select(Enrollment)
            .where(Enrollment.course_id == course.id, Enrollment.status == "approved")
            .options(selectinload(Enrollment.student))
            .order_by(Enrollment.enrolled_at.asc())
        ).all()
    )
    pending_count = db.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.course_id == course.id, Enrollment.status == "pending"
        )
    ) or 0

    sets = list(
        db.scalars(
            select(QuestionSet)
            .where(visible_sets(course))
            .options(selectinload(QuestionSet.items))
            .order_by(QuestionSet.id.asc())
        ).all()
    )
    enrolled_ids = [e.student_id for e in approved_enrs]
    submissions = list(db.scalars(
        select(QuestionSetSubmission)
        .where(QuestionSetSubmission.classroom_id == course.id,
               QuestionSetSubmission.student_id.in_(enrolled_ids),
               QuestionSetSubmission.status == "submitted")
        .options(selectinload(QuestionSetSubmission.question_set))
        .order_by(QuestionSetSubmission.submitted_at.desc())
    ))
    sessions = db.scalars(
        select(QuizSession)
        .where(QuizSession.classroom_id == course.id, QuizSession.student_id.in_(enrolled_ids))
        .options(selectinload(QuizSession.attempts), selectinload(QuizSession.topic))
        .order_by(QuizSession.started_at.desc())
    )
    quizzes_by_student: dict[int, list[dict]] = {}
    for session in sessions:
        quizzes_by_student.setdefault(session.student_id, []).append({
            "session_id": session.id,
            "title": session.topic.title,
            "status": session.status,
            "correct": sum(a.is_correct for a in session.attempts),
            "answered": len(session.attempts),
            "date": session.completed_at or session.started_at,
        })

    subs_by_student: dict[int, list[QuestionSetSubmission]] = {}
    for sub in submissions:
        subs_by_student.setdefault(sub.student_id, []).append(sub)

    student_rows = []
    for enr in approved_enrs:
        st_subs = subs_by_student.get(enr.student_id, [])
        marks_earned = sum(s.marks_obtained for s in st_subs)
        marks_total = sum(s.total_marks_possible for s in st_subs)
        avg_pct = round((marks_earned / marks_total) * 100, 1) if marks_total > 0 else None
        student_rows.append(
            {
                "student_id": enr.student_id,
                "student_name": enr.student.full_name,
                "student_email": enr.student.email,
                "quizzes": quizzes_by_student.get(enr.student_id, []),
                "sets_attempted": len({s.question_set_id for s in st_subs}),
                "submissions_count": len(st_subs),
                "total_marks_earned": round(marks_earned, 2),
                "total_marks_possible": round(marks_total, 2),
                "average_percentage": avg_pct,
                "submissions": [
                    {
                        "submission_id": s.id,
                        "question_set_id": s.question_set_id,
                        "question_set_title": s.question_set.title,
                        "marks_obtained": round(s.marks_obtained, 2),
                        "total_marks_possible": round(s.total_marks_possible, 2),
                        "percentage": round(s.percentage, 1),
                        "submitted_at": s.submitted_at,
                    }
                    for s in st_subs
                ],
            }
        )

    all_pcts = [s.percentage for s in submissions]
    class_avg = round(sum(all_pcts) / len(all_pcts), 1) if all_pcts else None

    return {
        "course_id": course.id,
        "course_title": course.title,
        "class_code": course.class_code,
        "approved_students_count": len(approved_enrs),
        "pending_requests_count": pending_count,
        "question_sets_count": len(sets),
        "published_sets_count": sum(1 for s in sets if s.is_published),
        "total_submissions": len(submissions),
        "total_quizzes": sum(map(len, quizzes_by_student.values())),
        "class_average_percentage": class_avg,
        "highest_percentage": round(max(all_pcts), 1) if all_pcts else None,
        "lowest_percentage": round(min(all_pcts), 1) if all_pcts else None,
        "students": student_rows,
    }


# ============================================================================
# STUDENT: Published Question Sets, Attempts & Server-Side Grading
# ============================================================================


@router.get(
    "/student/courses/{course_id}/question-sets",
    response_model=List[QuestionSetStudentSummaryOut],
)
def list_student_question_sets(
    course_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> List[QuestionSetStudentSummaryOut]:
    """List open practice or assigned sets, each with its own progress."""
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    classroom_id = practice_context(db, student.id, course, None)

    sets = list(
        db.scalars(
            select(QuestionSet)
            .where(visible_sets(course), QuestionSet.is_published.is_(True))
            .options(selectinload(QuestionSet.items), selectinload(QuestionSet.course))
            .order_by(QuestionSet.id.asc())
        ).all()
    )

    attempts: dict[int, list[QuestionSetSubmission]] = {}
    for sub in db.scalars(
        select(QuestionSetSubmission)
        .where(QuestionSetSubmission.question_set_id.in_([s.id for s in sets]),
               QuestionSetSubmission.student_id == student.id,
               QuestionSetSubmission.classroom_id == classroom_id)
        .order_by(QuestionSetSubmission.started_at.desc())
    ):
        attempts.setdefault(sub.question_set_id, []).append(sub)
    out: List[QuestionSetStudentSummaryOut] = []
    for qset in sets:
        subs = attempts.get(qset.id, [])
        submitted = [s for s in subs if s.status == "submitted"]
        best = max(submitted, key=lambda s: s.percentage) if submitted else None
        latest = subs[0] if subs else None
        out.append(
            QuestionSetStudentSummaryOut(
                course_title=qset.course.title,
                id=qset.id,
                course_id=qset.course_id,
                title=qset.title,
                description=qset.description,
                question_count=len(qset.items),
                total_marks=round(sum(item.marks for item in qset.items), 2),
                attempts_count=len(submitted),
                best_marks=round(best.marks_obtained, 2) if best else None,
                best_percentage=round(best.percentage, 1) if best else None,
                latest_submission_id=latest.id if latest else None,
                latest_status=latest.status if latest else None,
            )
        )
    return out


@router.post(
    "/student/question-sets/{set_id}/start",
    response_model=SubmissionStartOut,
    status_code=status.HTTP_201_CREATED,
)
def start_question_set_attempt(
    set_id: int,
    classroom_id: int | None = Query(default=None, gt=0),
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> SubmissionStartOut:
    """Create a submission attempt and return questions WITHOUT correct answers."""
    qset = db.scalar(
        select(QuestionSet)
        .where(QuestionSet.id == set_id)
        .options(
            selectinload(QuestionSet.course),
            selectinload(QuestionSet.items)
            .selectinload(QuestionSetItem.question)
            .selectinload(Question.options),
        )
    )
    if not qset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question set not found")
    classroom_id = practice_context(db, student.id, qset.course, classroom_id, qset.id)
    if not qset.is_published:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This question set is not published yet",
        )
    if not qset.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This question set has no questions",
        )

    total_marks = round(sum(float(item.marks) for item in qset.items), 2)
    submission = QuestionSetSubmission(
        classroom_id=classroom_id,
        question_set_id=qset.id,
        student_id=student.id,
        total_marks_possible=total_marks,
        marks_obtained=0.0,
        percentage=0.0,
        status="in_progress",
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    questions_out = [
        QuestionSetItemStudentOut(
            question_id=item.question_id,
            question_text=item.question.question_text,
            marks=float(item.marks),
            order_index=item.order_index,
            options=[
                QuestionOptionStudentOut.model_validate(opt) for opt in item.question.options
            ],
        )
        for item in qset.items
    ]
    return SubmissionStartOut(
        classroom_id=submission.classroom_id,
        submission_id=submission.id,
        question_set_id=qset.id,
        question_set_title=qset.title,
        course_id=qset.course_id,
        course_title=qset.course.title,
        total_marks_possible=total_marks,
        status=submission.status,
        started_at=submission.started_at,
        questions=questions_out,
    )


@router.get(
    "/student/submissions/{submission_id}",
    response_model=SubmissionStartOut | SubmissionResultOut,
)
def get_student_submission(
    submission_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Fetch an active attempt (no answers) or graded result (with marks & feedback)."""
    sub = db.scalar(
        select(QuestionSetSubmission)
        .where(QuestionSetSubmission.id == submission_id)
        .options(
            selectinload(QuestionSetSubmission.student),
            selectinload(QuestionSetSubmission.question_set).selectinload(QuestionSet.course),
            selectinload(QuestionSetSubmission.question_set)
            .selectinload(QuestionSet.items)
            .selectinload(QuestionSetItem.question)
            .selectinload(Question.options),
            selectinload(QuestionSetSubmission.answers)
            .selectinload(QuestionSetAnswer.question)
            .selectinload(Question.options),
            selectinload(QuestionSetSubmission.answers).selectinload(
                QuestionSetAnswer.selected_option
            ),
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    if sub.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own submissions",
        )

    if sub.status == "submitted":
        return _serialize_submission_result(db, sub)
    _check_active_submission(db, sub)

    questions_out = [
        QuestionSetItemStudentOut(
            question_id=item.question_id,
            question_text=item.question.question_text,
            marks=float(item.marks),
            order_index=item.order_index,
            options=[
                QuestionOptionStudentOut.model_validate(opt) for opt in item.question.options
            ],
        )
        for item in sub.question_set.items
    ]
    return SubmissionStartOut(
        classroom_id=sub.classroom_id,
        submission_id=sub.id,
        question_set_id=sub.question_set_id,
        question_set_title=sub.question_set.title,
        course_id=sub.question_set.course_id,
        course_title=sub.question_set.course.title,
        total_marks_possible=round(float(sub.total_marks_possible), 2),
        status=sub.status,
        started_at=sub.started_at,
        questions=questions_out,
    )


@router.post(
    "/student/submissions/{submission_id}/submit",
    response_model=SubmissionResultOut,
)
def submit_question_set_answers(
    submission_id: int,
    payload: SubmissionSubmitRequest,
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> SubmissionResultOut:
    """
    Grade all submitted answers server-side in a single transaction,
    calculate total marks and percentage, and lock the submission.
    """
    sub = db.scalar(
        select(QuestionSetSubmission)
        .where(QuestionSetSubmission.id == submission_id)
        .options(
            selectinload(QuestionSetSubmission.question_set)
            .selectinload(QuestionSet.items)
            .selectinload(QuestionSetItem.question)
            .selectinload(Question.options),
            selectinload(QuestionSetSubmission.question_set).selectinload(QuestionSet.course),
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    if sub.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot submit another student's attempt",
        )
    _check_active_submission(db, sub)
    if sub.status == "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This submission has already been graded",
        )

    items_by_qid = {item.question_id: item for item in sub.question_set.items}
    seen_qids: set[int] = set()
    marks_obtained = 0.0
    total_possible = round(sum(float(item.marks) for item in sub.question_set.items), 2)

    for choice in payload.answers:
        if choice.question_id in seen_qids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate answer for question {choice.question_id}",
            )
        seen_qids.add(choice.question_id)

        item = items_by_qid.get(choice.question_id)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question {choice.question_id} is not part of this question set",
            )
        option = next(
            (o for o in item.question.options if o.id == choice.selected_option_id), None
        )
        if not option:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Selected option does not belong to question {choice.question_id}",
            )

        is_correct = bool(option.is_correct)
        awarded = float(item.marks) if is_correct else 0.0
        marks_obtained += awarded

        db.add(
            QuestionSetAnswer(
                submission_id=sub.id,
                question_id=choice.question_id,
                selected_option_id=choice.selected_option_id,
                is_correct=is_correct,
                marks_awarded=awarded,
            )
        )

    sub.total_marks_possible = total_possible
    sub.marks_obtained = round(marks_obtained, 2)
    sub.percentage = round((marks_obtained / total_possible) * 100, 1) if total_possible > 0 else 0.0
    sub.status = "submitted"
    sub.submitted_at = datetime.now(timezone.utc)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate answer detected during submission",
        ) from exc

    reloaded = db.scalar(
        select(QuestionSetSubmission)
        .where(QuestionSetSubmission.id == sub.id)
        .options(
            selectinload(QuestionSetSubmission.student),
            selectinload(QuestionSetSubmission.question_set).selectinload(QuestionSet.course),
            selectinload(QuestionSetSubmission.question_set).selectinload(QuestionSet.items),
            selectinload(QuestionSetSubmission.answers)
            .selectinload(QuestionSetAnswer.question)
            .selectinload(Question.options),
            selectinload(QuestionSetSubmission.answers).selectinload(
                QuestionSetAnswer.selected_option
            ),
        )
    )
    assert reloaded is not None
    return _serialize_submission_result(db, reloaded)
