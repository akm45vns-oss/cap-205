"""
Adaptive Quiz Engine API routes (role='student'):
- POST /api/quizzes/start
- GET  /api/quizzes/{session_id}
- POST /api/quizzes/{session_id}/answer
- POST /api/quizzes/{session_id}/complete
- GET  /api/quizzes/{session_id}/results
"""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.ml.bkt import DEFAULT_P_L0, recommend_difficulty, update_mastery
from app.models.course import Enrollment, Topic
from app.models.quiz import Attempt, Question, QuestionOption, QuizSession, StudentMastery
from app.models.user import User
from app.schemas.quiz import (
    AnswerFeedbackOut,
    AnswerSubmitRequest,
    AttemptResultItemOut,
    QuestionOptionStudentOut,
    QuestionStudentOut,
    QuizResultOut,
    QuizSessionStateOut,
    QuizStartRequest,
)
from app.services.quiz_engine import (
    DEFAULT_QUIZ_LENGTH,
    get_student_topic_mastery,
    parse_assigned_question_ids,
    select_next_adaptive_question,
)
from app.utils.security import require_role, verify_csrf

router = APIRouter(prefix="/api/quizzes", tags=["Quizzes"])


def _get_owned_session(db: Session, session_id: int, student_id: int) -> QuizSession:
    session = db.scalar(
        select(QuizSession)
        .where(QuizSession.id == session_id)
        .options(
            selectinload(QuizSession.topic).selectinload(Topic.course),
            selectinload(QuizSession.attempts),
        )
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz session not found")
    if session.student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot access another student's quiz session",
        )
    return session


def _target_quiz_length(db: Session, topic_id: int) -> int:
    topic_q_count = (
        db.scalar(select(func.count(Question.id)).where(Question.topic_id == topic_id)) or 0
    )
    return min(DEFAULT_QUIZ_LENGTH, topic_q_count)


def _build_session_state(db: Session, session: QuizSession) -> QuizSessionStateOut:
    assigned_ids = parse_assigned_question_ids(session.assigned_question_ids)
    answered_ids = {a.question_id for a in session.attempts}
    next_q_id = next((qid for qid in assigned_ids if qid not in answered_ids), None)

    current_question_out = None
    if next_q_id is not None and session.status == "in_progress":
        q = db.scalar(
            select(Question)
            .where(Question.id == next_q_id)
            .options(selectinload(Question.options))
        )
        if q:
            # Never expose is_correct or explanation before submission
            current_question_out = QuestionStudentOut(
                id=q.id,
                topic_id=q.topic_id,
                question_text=q.question_text,
                difficulty=q.difficulty,
                options=[
                    QuestionOptionStudentOut(id=opt.id, option_text=opt.option_text)
                    for opt in q.options
                ],
            )

    answered_count = len(answered_ids)
    total_questions = _target_quiz_length(db, session.topic_id)
    if session.status == "completed" and answered_count > 0:
        total_questions = max(total_questions, answered_count)

    current_num = min(answered_count + 1, total_questions) if total_questions > 0 else 0
    current_mastery = get_student_topic_mastery(db, session.student_id, session.topic_id)

    return QuizSessionStateOut(
        session_id=session.id,
        topic_id=session.topic_id,
        topic_title=session.topic.title,
        course_id=session.topic.course_id,
        course_title=session.topic.course.title,
        status=session.status,
        total_questions=total_questions,
        answered_count=answered_count,
        current_question_number=current_num,
        current_mastery=round(current_mastery, 4),
        current_question=current_question_out,
    )


@router.post("/start", response_model=QuizSessionStateOut, status_code=status.HTTP_201_CREATED)
def start_quiz(
    payload: QuizStartRequest,
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> QuizSessionStateOut:
    """
    Start an adaptive quiz session.
    Selects ONLY the first question dynamically based on the student's current BKT mastery.
    """
    topic = db.scalar(
        select(Topic).where(Topic.id == payload.topic_id).options(selectinload(Topic.course))
    )
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    enrolled = db.scalar(
        select(Enrollment.id).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == topic.course_id,
            Enrollment.status == "approved",
        )
    )
    if not enrolled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your enrollment must be approved by the teacher before starting a quiz",
        )

    first_q, _target_diff, _actual_diff, _reason = select_next_adaptive_question(
        db, student_id=student.id, topic_id=topic.id, excluded_question_ids=[]
    )
    if not first_q:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This topic does not have any questions yet",
        )

    session = QuizSession(
        student_id=student.id,
        topic_id=topic.id,
        assigned_question_ids=json.dumps([first_q.id]),
        status="in_progress",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    loaded_session = _get_owned_session(db, session.id, student.id)
    return _build_session_state(db, loaded_session)


@router.get("/{session_id}", response_model=QuizSessionStateOut)
def get_quiz_session(
    session_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> QuizSessionStateOut:
    """Retrieve the current assigned question and BKT mastery for a quiz session."""
    session = _get_owned_session(db, session_id, student.id)
    return _build_session_state(db, session)


@router.post("/{session_id}/answer", response_model=AnswerFeedbackOut)
def submit_answer(
    session_id: int,
    payload: AnswerSubmitRequest,
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> AnswerFeedbackOut:
    """
    Validate a student's answer on the backend, update BKT topic mastery,
    save Attempt + StudentMastery + next adaptive question in a single transaction.
    """
    session = _get_owned_session(db, session_id, student.id)
    if session.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This quiz session is already completed",
        )

    assigned_ids = parse_assigned_question_ids(session.assigned_question_ids)
    if payload.question_id not in assigned_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This question was not assigned to your quiz session",
        )

    duplicate = db.scalar(
        select(Attempt.id).where(
            Attempt.quiz_session_id == session.id,
            Attempt.question_id == payload.question_id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted an answer for this question",
        )

    question = db.scalar(
        select(Question)
        .where(Question.id == payload.question_id)
        .options(selectinload(Question.options))
    )
    if not question:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")

    selected_opt: QuestionOption | None = next(
        (opt for opt in question.options if opt.id == payload.selected_option_id), None
    )
    if not selected_opt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected option does not belong to this question",
        )

    correct_opt = next((opt for opt in question.options if opt.is_correct), None)
    if not correct_opt:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Question configuration error: no correct option found",
        )

    is_correct = bool(selected_opt.is_correct)

    # Retrieve or initialize StudentMastery row for (student, topic)
    sm = db.scalar(
        select(StudentMastery).where(
            StudentMastery.student_id == student.id,
            StudentMastery.topic_id == session.topic_id,
        )
    )
    if not sm:
        sm = StudentMastery(
            student_id=student.id,
            topic_id=session.topic_id,
            mastery_probability=DEFAULT_P_L0,
            total_attempts=0,
            correct_attempts=0,
        )
        db.add(sm)
        db.flush()

    mastery_before = float(sm.mastery_probability)
    mastery_after = update_mastery(mastery_before, is_correct=is_correct)
    mastery_change = round(mastery_after - mastery_before, 4)

    attempt = Attempt(
        quiz_session_id=session.id,
        student_id=student.id,
        question_id=question.id,
        selected_option_id=selected_opt.id,
        is_correct=is_correct,
        response_time_seconds=payload.response_time_seconds,
        mastery_before=mastery_before,
        mastery_after=mastery_after,
        difficulty_at_attempt=question.difficulty,
    )
    db.add(attempt)

    sm.mastery_probability = mastery_after
    sm.total_attempts += 1
    if is_correct:
        sm.correct_attempts += 1
    sm.updated_at = datetime.now(timezone.utc)

    answered_count = len(session.attempts) + 1
    total_questions = _target_quiz_length(db, session.topic_id)
    next_difficulty = recommend_difficulty(mastery_after)

    before_pct = round(mastery_before * 100)
    after_pct = round(mastery_after * 100)
    trend_word = "increased" if mastery_after >= mastery_before else "decreased"

    session_completed = answered_count >= total_questions
    if session_completed:
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        rec_reason = (
            f"Your estimated mastery {trend_word} from {before_pct}% to {after_pct}%. "
            f"Quiz complete — recommended level for your next session is {next_difficulty}."
        )
    else:
        next_q, target_diff, actual_diff, fallback_note = select_next_adaptive_question(
            db,
            student_id=student.id,
            topic_id=session.topic_id,
            excluded_question_ids=assigned_ids,
            mastery_override=mastery_after,
        )
        if not next_q:
            session_completed = True
            session.status = "completed"
            session.completed_at = datetime.now(timezone.utc)
            rec_reason = (
                f"Your estimated mastery {trend_word} from {before_pct}% to {after_pct}%. "
                "No more questions remain in this topic."
            )
        else:
            assigned_ids.append(next_q.id)
            session.assigned_question_ids = json.dumps(assigned_ids)
            next_difficulty = actual_diff or target_diff
            if actual_diff == target_diff:
                rec_reason = (
                    f"Your estimated mastery {trend_word} from {before_pct}% to {after_pct}%. "
                    f"Your next question will be {next_difficulty} difficulty."
                )
            else:
                rec_reason = (
                    f"Your estimated mastery {trend_word} from {before_pct}% to {after_pct}%. "
                    f"{fallback_note}"
                )

    db.commit()

    return AnswerFeedbackOut(
        question_id=question.id,
        selected_option_id=selected_opt.id,
        is_correct=is_correct,
        correct_option_id=correct_opt.id,
        correct_option_text=correct_opt.option_text,
        explanation=question.explanation,
        answered_count=answered_count,
        total_questions=total_questions,
        session_completed=session_completed,
        mastery_before=round(mastery_before, 4),
        mastery_after=round(mastery_after, 4),
        mastery_change=mastery_change,
        next_difficulty=next_difficulty,
        recommendation_reason=rec_reason,
    )


@router.post("/{session_id}/complete")
def complete_quiz(
    session_id: int,
    student: User = Depends(require_role("student")),
    _csrf_ok: None = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> dict:
    """Explicitly mark a quiz session as completed."""
    session = _get_owned_session(db, session_id, student.id)
    if session.status != "completed":
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        db.commit()
    return {"message": "Quiz completed", "session_id": session.id}


@router.get("/{session_id}/results", response_model=QuizResultOut)
def get_quiz_results(
    session_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> QuizResultOut:
    """Calculate final quiz score and BKT mastery progression from stored Attempt records."""
    session = _get_owned_session(db, session_id, student.id)

    attempts = list(
        db.scalars(
            select(Attempt)
            .where(Attempt.quiz_session_id == session.id)
            .options(
                selectinload(Attempt.question).selectinload(Question.options),
                selectinload(Attempt.selected_option),
            )
            .order_by(Attempt.attempted_at.asc(), Attempt.id.asc())
        ).all()
    )

    assigned_ids = parse_assigned_question_ids(session.assigned_question_ids)
    total_questions = (
        len(attempts)
        if session.status == "completed" and attempts
        else max(len(assigned_ids), len(attempts))
    )
    correct_answers = sum(1 for a in attempts if a.is_correct)
    score_percentage = (
        round((correct_answers / total_questions) * 100, 1) if total_questions > 0 else 0.0
    )

    mastery_before_quiz = attempts[0].mastery_before if attempts else None
    mastery_after_quiz = attempts[-1].mastery_after if attempts else None
    mastery_change = (
        round(mastery_after_quiz - mastery_before_quiz, 4)
        if mastery_before_quiz is not None and mastery_after_quiz is not None
        else None
    )
    next_diff = (
        recommend_difficulty(mastery_after_quiz)
        if mastery_after_quiz is not None
        else "easy"
    )
    if mastery_after_quiz is None:
        rec_activity = "Start a practice quiz to establish your initial mastery."
    elif mastery_after_quiz < 0.40:
        rec_activity = f"Continue practicing {session.topic.title} at Easy difficulty to strengthen fundamentals."
    elif mastery_after_quiz < 0.75:
        rec_activity = f"Practice {session.topic.title} at Medium difficulty to build toward mastery."
    else:
        rec_activity = f"Great progress! Try Hard questions in {session.topic.title} or move to another topic."

    breakdown = []
    for att in attempts:
        correct_opt = next((opt for opt in att.question.options if opt.is_correct), None)
        breakdown.append(
            AttemptResultItemOut(
                question_id=att.question_id,
                question_text=att.question.question_text,
                difficulty=att.difficulty_at_attempt or att.question.difficulty,
                selected_option_text=att.selected_option.option_text,
                correct_option_text=correct_opt.option_text if correct_opt else "N/A",
                is_correct=att.is_correct,
                explanation=att.question.explanation,
                response_time_seconds=att.response_time_seconds,
                mastery_before=round(att.mastery_before, 4) if att.mastery_before is not None else None,
                mastery_after=round(att.mastery_after, 4) if att.mastery_after is not None else None,
            )
        )

    return QuizResultOut(
        session_id=session.id,
        topic_id=session.topic_id,
        topic_title=session.topic.title,
        course_title=session.topic.course.title,
        status=session.status,
        started_at=session.started_at,
        completed_at=session.completed_at,
        total_questions=total_questions,
        correct_answers=correct_answers,
        score_percentage=score_percentage,
        mastery_before_quiz=round(mastery_before_quiz, 4) if mastery_before_quiz is not None else None,
        mastery_after_quiz=round(mastery_after_quiz, 4) if mastery_after_quiz is not None else None,
        mastery_change=mastery_change,
        recommended_next_difficulty=next_diff,
        recommended_next_activity=rec_activity,
        attempts=breakdown,
    )
