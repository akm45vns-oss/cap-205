"""
Teacher API routes (role='teacher'):
- Course creation, listing, detail, and editing (ownership enforced)
- Topic creation and editing
- Question bank CRUD (4 options, 1 correct, safe delete)
- Enrolled students and basic quiz attempt results
"""

from typing import List, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.ml.risk_predictor import (
    ModelArtifactNotFoundError,
    load_bkt_evaluation_summary,
    load_demo_examples,
    load_evaluation_summary,
    predict_oulad_risk,
)
from app.models.assessment import QuestionSet
from app.models.course import (
    Classroom, ClassroomCourse, ClassroomQuestionSet, Course, Enrollment, Topic,
)
from app.services.classrooms import classroom_progress, require_classroom
from app.models.quiz import Attempt, Question, QuestionOption, QuizSession
from app.models.user import User
from app.services.support_indicators import build_teacher_support_indicators
from app.schemas.course import (
    CourseCreate,
    CourseDetailOut,
    CourseOut,
    CourseUpdate,
    TopicCreate,
    TopicOut,
    TopicUpdate,
)
from app.schemas.quiz import (
    QuestionCreate,
    QuestionOptionTeacherOut,
    QuestionTeacherOut,
    QuestionUpdate,
)
from app.utils.security import require_role, verify_csrf

router = APIRouter(prefix="/api/teacher", tags=["Teacher"])


def _get_owned_course(db: Session, course_id: int, teacher_id: int) -> Course:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    if course.teacher_id != teacher_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own courses",
        )
    return course


def _get_owned_topic(db: Session, topic_id: int, teacher_id: int) -> Topic:
    topic = db.get(Topic, topic_id)
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
    _get_owned_course(db, topic.course_id, teacher_id)
    return topic


def _serialize_teacher_question(question: Question) -> QuestionTeacherOut:
    return QuestionTeacherOut(
        id=question.id,
        topic_id=question.topic_id,
        topic_title=question.topic.title,
        course_id=question.topic.course_id,
        course_title=question.topic.course.title,
        question_text=question.question_text,
        difficulty=question.difficulty,
        explanation=question.explanation,
        created_at=question.created_at,
        options=[QuestionOptionTeacherOut.model_validate(opt) for opt in question.options],
    )


def _enrollment_counts(db: Session, course_id: int) -> tuple[int, int]:
    approved = db.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.course_id == course_id, Enrollment.status == "approved"
        )
    ) or 0
    pending = db.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.course_id == course_id, Enrollment.status == "pending"
        )
    ) or 0
    return approved, pending


@router.get("/courses", response_model=List[CourseOut])
def list_teacher_courses(
    teacher: User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db),
) -> List[CourseOut]:
    """List all classrooms/courses owned by the authenticated teacher."""
    def enrollments(state):
        return select(func.count(Enrollment.id)).where(
            Enrollment.course_id == Course.id, Enrollment.status == state
        ).scalar_subquery()

    topics = select(func.count(Topic.id)).where(Topic.course_id == Course.id).scalar_subquery()
    rows = db.execute(
        select(Course, topics, enrollments("approved"), enrollments("pending"))
        .where(Course.teacher_id == teacher.id).order_by(Course.id.desc())
    )
    results: List[CourseOut] = []
    for course, topic_count, approved_count, pending_count in rows:
        if course.is_public:
            approved_count = pending_count = 0
        results.append(
            CourseOut(
                id=course.id,
                title=course.title,
                description=course.description,
                is_public=course.is_public,
                class_code="" if course.is_public else course.class_code,
                teacher_id=course.teacher_id,
                teacher_name=teacher.full_name,
                created_at=course.created_at,
                topic_count=topic_count,
                approved_count=approved_count,
                pending_count=pending_count,
            )
        )
    return results


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> CourseOut:
    """Create a new classroom/course owned by the authenticated teacher."""
    from app.models.course import generate_class_code

    if teacher.role == "admin" and not payload.is_public:
        raise HTTPException(403, "Only teachers can create classrooms")
    code = generate_class_code()
    while db.scalar(select(Course.id).where(Course.class_code == code)):
        code = generate_class_code()

    course = Course(
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        class_code=code,
        is_public=payload.is_public,
        teacher_id=teacher.id,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return CourseOut(
        id=course.id,
        title=course.title,
        description=course.description,
        is_public=course.is_public,
        class_code="" if course.is_public else course.class_code,
        teacher_id=course.teacher_id,
        teacher_name=teacher.full_name,
        created_at=course.created_at,
        topic_count=0,
        approved_count=0,
        pending_count=0,
    )


@router.get("/courses/{course_id}", response_model=CourseDetailOut)
def get_teacher_course_detail(
    course_id: int,
    teacher: User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    """Get details and topics for a classroom owned by the teacher."""
    course = _get_owned_course(db, course_id, teacher.id)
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
    approved_count, pending_count = (0, 0) if course.is_public else _enrollment_counts(db, course.id)
    return CourseDetailOut(
        id=course.id,
        title=course.title,
        description=course.description,
        is_public=course.is_public,
        class_code="" if course.is_public else course.class_code,
        teacher_id=course.teacher_id,
        teacher_name=teacher.full_name,
        created_at=course.created_at,
        approved_count=approved_count,
        pending_count=pending_count,
        topics=topic_outs,
    )


@router.put("/courses/{course_id}", response_model=CourseOut)
def update_course(
    course_id: int,
    payload: CourseUpdate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> CourseOut:
    """Edit classroom title or description."""
    course = _get_owned_course(db, course_id, teacher.id)
    course.title = payload.title.strip()
    course.description = payload.description.strip() if payload.description else None
    db.commit()
    db.refresh(course)
    topic_count = db.scalar(
        select(func.count(Topic.id)).where(Topic.course_id == course.id)
    ) or 0
    approved_count, pending_count = (0, 0) if course.is_public else _enrollment_counts(db, course.id)
    return CourseOut(
        id=course.id,
        title=course.title,
        description=course.description,
        is_public=course.is_public,
        class_code="" if course.is_public else course.class_code,
        teacher_id=course.teacher_id,
        teacher_name=teacher.full_name,
        created_at=course.created_at,
        topic_count=topic_count,
        approved_count=approved_count,
        pending_count=pending_count,
    )


@router.post(
    "/courses/{course_id}/topics",
    response_model=TopicOut,
    status_code=status.HTTP_201_CREATED,
)
def create_topic(
    course_id: int,
    payload: TopicCreate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> TopicOut:
    """Add a topic to a course owned by the teacher."""
    _get_owned_course(db, course_id, teacher.id)
    topic = Topic(
        course_id=course_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
    )
    db.add(topic)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A topic with this title already exists in the course",
        ) from exc
    db.refresh(topic)
    return TopicOut(
        id=topic.id,
        course_id=topic.course_id,
        title=topic.title,
        description=topic.description,
        question_count=0,
    )


@router.put("/topics/{topic_id}", response_model=TopicOut)
def update_topic(
    topic_id: int,
    payload: TopicUpdate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> TopicOut:
    """Edit an existing topic owned by the teacher."""
    topic = _get_owned_topic(db, topic_id, teacher.id)
    topic.title = payload.title.strip()
    topic.description = payload.description.strip() if payload.description else None
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A topic with this title already exists in the course",
        ) from exc
    db.refresh(topic)
    q_count = db.scalar(select(func.count(Question.id)).where(Question.topic_id == topic.id)) or 0
    return TopicOut(
        id=topic.id,
        course_id=topic.course_id,
        title=topic.title,
        description=topic.description,
        question_count=q_count,
    )


@router.get("/topics")
def list_author_topics(
    author: User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Question bank topics are independent of the classroom performance report."""
    rows = db.execute(
        select(Topic.id, Topic.title, Course.title.label("course_title"))
        .join(Course).where(Course.teacher_id == author.id).order_by(Course.title, Topic.id)
    )
    return [dict(row) for row in rows.mappings()]


@router.get("/questions", response_model=List[QuestionTeacherOut])
def list_teacher_questions(
    course_id: int | None = Query(default=None),
    topic_id: int | None = Query(default=None),
    teacher: User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db),
) -> List[QuestionTeacherOut]:
    """List questions belonging to the teacher's courses."""
    stmt = (
        select(Question)
        .join(Topic, Question.topic_id == Topic.id)
        .join(Course, Topic.course_id == Course.id)
        .where(Course.teacher_id == teacher.id)
        .options(
            selectinload(Question.options),
            selectinload(Question.topic).selectinload(Topic.course),
        )
        .order_by(Question.id.desc())
    )
    if course_id is not None:
        stmt = stmt.where(Course.id == course_id)
    if topic_id is not None:
        stmt = stmt.where(Topic.id == topic_id)

    questions = list(db.scalars(stmt).all())
    return [_serialize_teacher_question(q) for q in questions]


@router.post(
    "/questions",
    response_model=QuestionTeacherOut,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    payload: QuestionCreate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionTeacherOut:
    """Create a 4-option MCQ under a topic owned by the teacher."""
    _get_owned_topic(db, payload.topic_id, teacher.id)

    question = Question(
        topic_id=payload.topic_id,
        question_text=payload.question_text.strip(),
        difficulty=payload.difficulty,
        explanation=payload.explanation.strip(),
    )
    for opt in payload.options:
        question.options.append(
            QuestionOption(option_text=opt.option_text.strip(), is_correct=opt.is_correct)
        )

    db.add(question)
    db.commit()
    db.refresh(question)

    loaded = db.scalar(
        select(Question)
        .where(Question.id == question.id)
        .options(
            selectinload(Question.options),
            selectinload(Question.topic).selectinload(Topic.course),
        )
    )
    return _serialize_teacher_question(loaded)


@router.put("/questions/{question_id}", response_model=QuestionTeacherOut)
def update_question(
    question_id: int,
    payload: QuestionUpdate,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuestionTeacherOut:
    """Edit an MCQ's text, difficulty, explanation, and options."""
    question = db.scalar(
        select(Question)
        .where(Question.id == question_id)
        .options(
            selectinload(Question.options),
            selectinload(Question.topic).selectinload(Topic.course),
        )
    )
    if not question:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")
    _get_owned_course(db, question.topic.course_id, teacher.id)

    question.question_text = payload.question_text.strip()
    question.difficulty = payload.difficulty
    question.explanation = payload.explanation.strip()

    # Update existing 4 options in place if count matches, preserving option IDs for historical attempts
    if len(question.options) == 4:
        for existing_opt, new_opt in zip(question.options, payload.options):
            existing_opt.option_text = new_opt.option_text.strip()
            existing_opt.is_correct = new_opt.is_correct
    else:
        question.options.clear()
        for new_opt in payload.options:
            question.options.append(
                QuestionOption(
                    option_text=new_opt.option_text.strip(),
                    is_correct=new_opt.is_correct,
                )
            )

    db.commit()
    db.refresh(question)
    return _serialize_teacher_question(question)


@router.delete("/questions/{question_id}")
def delete_question(
    question_id: int,
    teacher: User = Depends(require_role("teacher", "admin")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict:
    """Safely remove an unused question; reject if referenced by historical attempts."""
    question = db.scalar(
        select(Question)
        .where(Question.id == question_id)
        .options(selectinload(Question.topic))
    )
    if not question:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")
    _get_owned_course(db, question.topic.course_id, teacher.id)

    attempt_count = db.scalar(
        select(func.count(Attempt.id)).where(Attempt.question_id == question_id)
    ) or 0
    if attempt_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete this question because students have already attempted it.",
        )

    db.delete(question)
    db.commit()
    return {"message": "Question deleted successfully"}


@router.get("/classrooms/{classroom_id}/assignments")
def list_assignments(
    classroom_id: int,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List public material without disclosing the author's question bank or answers."""
    room = require_classroom(db, _get_owned_course(db, classroom_id, teacher.id))
    courses = db.scalars(
        select(Course).where(Course.is_public.is_(True))
        .options(selectinload(Course.question_sets.and_(QuestionSet.is_published.is_(True))))
        .order_by(Course.title)
    )
    linked = {c.id for c in room.courses}
    individual = {s.id for s in room.question_sets}
    return [
        {
            "id": c.id, "title": c.title, "assigned": c.id in linked,
            "sets": [
                {"id": s.id, "title": s.title, "assigned": s.id in individual}
                for s in sorted(c.question_sets, key=lambda s: s.id)
            ],
        }
        for c in courses
    ]


@router.put("/classrooms/{classroom_id}/assignments/{kind}/{item_id}")
def assign_material(
    classroom_id: int, kind: Literal["courses", "sets"], item_id: int,
    teacher: User = Depends(require_role("teacher")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict:
    require_classroom(db, _get_owned_course(db, classroom_id, teacher.id))
    if kind == "courses":
        source = db.get(Course, item_id)
        if not source or not source.is_public:
            raise HTTPException(404, "Public course not found")
        link = ClassroomCourse(classroom_id=classroom_id, course_id=item_id)
    else:
        qset = db.get(QuestionSet, item_id)
        if not qset or not qset.is_published or not qset.course.is_public:
            raise HTTPException(404, "Published public set not found")
        link = ClassroomQuestionSet(classroom_id=classroom_id, question_set_id=item_id)
    db.merge(link)
    db.commit()
    return {"assigned": True}


@router.delete("/classrooms/{classroom_id}/assignments/{kind}/{item_id}")
def unassign_material(
    classroom_id: int, kind: Literal["courses", "sets"], item_id: int,
    teacher: User = Depends(require_role("teacher")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict:
    """Remove a link only. Historical work keeps its original scope."""
    require_classroom(db, _get_owned_course(db, classroom_id, teacher.id))
    model = ClassroomCourse if kind == "courses" else ClassroomQuestionSet
    link = db.get(model, (classroom_id, item_id))
    if link:
        db.delete(link)
        db.commit()
    return {"assigned": False}


@router.get("/students")
def get_teacher_students_and_results(
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> dict:
    """Return enrolled students and quiz session results for the teacher's courses."""
    enrollments = list(
        db.scalars(
            select(Enrollment)
            .join(Course, Enrollment.course_id == Course.id)
            .where(Course.teacher_id == teacher.id, Course.is_public.is_(False), Enrollment.status == "approved")
            .options(selectinload(Enrollment.student), selectinload(Enrollment.course))
            .order_by(Enrollment.enrolled_at.desc())
        ).all()
    )

    enrolled_list = [
        {
            "student_id": enr.student_id,
            "student_name": enr.student.full_name,
            "student_email": enr.student.email,
            "course_id": enr.course_id,
            "course_title": enr.course.title,
            "enrolled_at": enr.enrolled_at,
        }
        for enr in enrollments
    ]

    sessions = list(
        db.scalars(
            select(QuizSession)
            .join(Course, QuizSession.classroom_id == Course.id)
            .join(Enrollment, (Enrollment.course_id == Course.id) &
                  (Enrollment.student_id == QuizSession.student_id))
            .where(Course.teacher_id == teacher.id, Enrollment.status == "approved")
            .options(
                selectinload(QuizSession.student),
                selectinload(QuizSession.topic),
                selectinload(QuizSession.classroom).selectinload(Classroom.content),
                selectinload(QuizSession.attempts),
            )
            .order_by(QuizSession.started_at.desc())
        ).all()
    )

    results_list = []
    for sess in sessions:
        total_q = len(sess.attempts)
        correct_q = sum(1 for a in sess.attempts if a.is_correct)
        score = round((correct_q / total_q) * 100, 1) if total_q > 0 else 0.0
        results_list.append(
            {
                "session_id": sess.id,
                "student_name": sess.student.full_name,
                "student_email": sess.student.email,
                "course_title": sess.classroom.content.title,
                "classroom_id": sess.classroom_id,
                "topic_title": sess.topic.title,
                "status": sess.status,
                "correct_answers": correct_q,
                "total_answered": total_q,
                "score_percentage": score,
                "started_at": sess.started_at,
                "completed_at": sess.completed_at,
            }
        )

    return {
        "enrollments": enrolled_list,
        "quiz_results": results_list,
    }


@router.get("/analytics")
def get_teacher_mastery_analytics(
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> dict:
    """
    Return student-wise and topic-wise BKT mastery analytics and a heatmap matrix
    scoped strictly to courses owned by the authenticated teacher.
    """
    courses = list(
        db.scalars(
            select(Course).where(Course.teacher_id == teacher.id, Course.is_public.is_(False)).order_by(Course.id.asc())
        ).all()
    )
    course_ids = [c.id for c in courses]
    if not course_ids:
        return {
            "topics": [],
            "heatmap": [],
            "topic_summary": [],
            "low_mastery_indicators": [],
            "enrolled_students_count": 0,
            "total_attempts": 0,
            "accuracy_percentage": None,
        }

    topics, mastery_map = classroom_progress(db, courses)

    enrollments = list(
        db.scalars(
            select(Enrollment)
            .where(Enrollment.course_id.in_(course_ids), Enrollment.status == "approved")
            .options(selectinload(Enrollment.student))
        ).all()
    )
    students_by_id: dict[int, User] = {}
    enrolled_courses_by_student: dict[int, set[int]] = {}
    for enr in enrollments:
        students_by_id[enr.student_id] = enr.student
        enrolled_courses_by_student.setdefault(enr.student_id, set()).add(enr.course_id)

    total_attempts = 0
    total_correct = 0
    low_mastery_indicators = []
    heatmap_rows = []

    for student_id, student in sorted(students_by_id.items(), key=lambda item: item[1].full_name):
        cells = []
        student_attempts = 0
        student_correct = 0
        student_masteries = []

        for topic in topics:
            if topic.course_id not in enrolled_courses_by_student.get(student_id, set()):
                cells.append({"topic_id": topic.id, "mastery_probability": None, "attempts": 0})
                continue

            sm = mastery_map.get((student_id, topic.course_id, topic.id))
            if sm and sm.total_attempts > 0:
                m_val = round(sm.mastery_probability, 4)
                cells.append(
                    {
                        "topic_id": topic.id,
                        "mastery_probability": m_val,
                        "attempts": sm.total_attempts,
                    }
                )
                student_attempts += sm.total_attempts
                student_correct += sm.correct_attempts
                student_masteries.append(m_val)
                if m_val < 0.40:
                    low_mastery_indicators.append(
                        {
                            "student_id": student_id,
                            "student_name": student.full_name,
                            "student_email": student.email,
                            "course_title": topic.course.title,
                            "topic_title": topic.title,
                            "mastery_probability": m_val,
                            "attempts": sm.total_attempts,
                            "label": "Learning Support Indicator (< 40% estimated mastery)",
                        }
                    )
            else:
                cells.append({"topic_id": topic.id, "mastery_probability": None, "attempts": 0})

        total_attempts += student_attempts
        total_correct += student_correct
        avg_mastery = (
            round(sum(student_masteries) / len(student_masteries), 4)
            if student_masteries
            else None
        )
        acc = (
            round((student_correct / student_attempts) * 100, 1)
            if student_attempts > 0
            else None
        )
        heatmap_rows.append(
            {
                "student_id": student_id,
                "student_name": student.full_name,
                "student_email": student.email,
                "average_mastery": avg_mastery,
                "total_attempts": student_attempts,
                "accuracy_percentage": acc,
                "cells": cells,
            }
        )

    topic_summary = []
    for topic in topics:
        t_rows = [
            m
            for (sid, room_id, tid), m in mastery_map.items()
            if room_id == topic.course_id and tid == topic.id and m.total_attempts > 0 and sid in students_by_id
        ]
        t_attempts = sum(m.total_attempts for m in t_rows)
        t_correct = sum(m.correct_attempts for m in t_rows)
        t_avg = (
            round(sum(m.mastery_probability for m in t_rows) / len(t_rows), 4)
            if t_rows
            else None
        )
        topic_summary.append(
            {
                "topic_id": topic.id,
                "topic_title": topic.title,
                "course_title": topic.course.title,
                "average_mastery": t_avg,
                "total_attempts": t_attempts,
                "accuracy_percentage": round((t_correct / t_attempts) * 100, 1) if t_attempts > 0 else None,
            }
        )

    overall_accuracy = (
        round((total_correct / total_attempts) * 100, 1) if total_attempts > 0 else None
    )

    return {
        "topics": [
            {"id": t.id, "title": t.title, "course_title": t.course.title} for t in topics
        ],
        "heatmap": heatmap_rows,
        "topic_summary": topic_summary,
        "low_mastery_indicators": low_mastery_indicators,
        "enrolled_students_count": len(students_by_id),
        "total_attempts": total_attempts,
        "accuracy_percentage": overall_accuracy,
    }


@router.get("/risk-overview")
def get_teacher_risk_overview(
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> dict:
    """
    Return two clearly separated sections:
    1. live_support: Rule-based learning support indicators from actual platform records.
    2. oulad_evaluation, bkt_evaluation & oulad_demo_examples: Saved ML evaluations & examples.
    """
    live_support = build_teacher_support_indicators(db, teacher.id)
    evaluation = load_evaluation_summary()
    bkt_evaluation = load_bkt_evaluation_summary()
    examples = load_demo_examples()
    try:
        from app.ml.risk_predictor import load_oulad_model

        load_oulad_model()
        model_available = True
    except ModelArtifactNotFoundError:
        model_available = False

    return {
        "live_support": live_support,
        "model_available": model_available,
        "oulad_evaluation": evaluation,
        "bkt_evaluation": bkt_evaluation,
        "oulad_demo_examples": examples,
    }


@router.post("/oulad-predict")
def predict_oulad_student_risk(
    features: dict,
    _teacher: User = Depends(require_role("teacher")),
    _csrf_ok: None = Depends(verify_csrf),
) -> dict:
    """
    Run the saved OULAD-trained ML model on validated Day-60 OULAD features.
    """
    try:
        return predict_oulad_risk(features)
    except ModelArtifactNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
