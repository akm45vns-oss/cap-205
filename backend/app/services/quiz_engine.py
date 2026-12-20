"""
Adaptive Quiz Engine Service (Phase 4).

Selects one question at a time based on the student's current BKT topic mastery,
avoids repeating questions within a session, prefers unattempted questions,
and falls back cleanly to the nearest available difficulty when needed.
"""

import json
import random
from typing import List, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.bkt import DEFAULT_P_L0, recommend_difficulty
from app.models.assessment import QuestionSet, QuestionSetItem
from app.models.quiz import Attempt, Question, StudentMastery

DEFAULT_QUIZ_LENGTH = 5

DIFFICULTY_FALLBACK_ORDER = {
    "easy": ["easy", "medium", "hard"],
    "medium": ["medium", "easy", "hard"],
    "hard": ["hard", "medium", "easy"],
}


def available_for_practice():
    """Allow bank questions and published material, excluding draft-only questions."""
    links = select(QuestionSetItem.id).where(QuestionSetItem.question_id == Question.id)
    published = links.join(QuestionSet).where(QuestionSet.is_published.is_(True))
    return ~links.exists() | published.exists()


def parse_assigned_question_ids(raw_json: str) -> List[int]:
    """Safely parse the JSON list of assigned question IDs on a QuizSession."""
    try:
        parsed = json.loads(raw_json)
        if isinstance(parsed, list):
            return [int(q_id) for q_id in parsed]
    except (ValueError, TypeError):
        pass
    return []


def get_student_topic_mastery(
    db: Session,
    student_id: int,
    topic_id: int,
) -> float:
    """Return current estimated BKT mastery for (student, topic), or P(L0)=0.20 if unattempted."""
    sm = db.scalar(
        select(StudentMastery).where(
            StudentMastery.student_id == student_id,
            StudentMastery.topic_id == topic_id,
        )
    )
    return sm.mastery_probability if sm else DEFAULT_P_L0


def select_next_adaptive_question(
    db: Session,
    student_id: int,
    topic_id: int,
    excluded_question_ids: List[int] | None = None,
    mastery_override: float | None = None,
) -> Tuple[Question | None, str, str | None, str]:
    """
    Dynamically select the next single question for a topic based on BKT mastery.

    Returns:
        (selected_question, target_difficulty, actual_difficulty, reason_message)
    """
    excluded = set(excluded_question_ids or [])
    mastery = (
        mastery_override
        if mastery_override is not None
        else get_student_topic_mastery(db, student_id, topic_id)
    )
    target_diff = recommend_difficulty(mastery)

    all_topic_questions = list(
        db.scalars(select(Question).where(Question.topic_id == topic_id, available_for_practice())).all()
    )
    available = [q for q in all_topic_questions if q.id not in excluded]
    if not available:
        return None, target_diff, None, "No more unattempted questions remain in this topic."

    # Identify questions recently attempted by this student to prefer fresh ones
    recent_ids = set(
        db.scalars(
            select(Attempt.question_id)
            .join(Question, Attempt.question_id == Question.id)
            .where(Attempt.student_id == student_id, Question.topic_id == topic_id)
            .order_by(Attempt.attempted_at.desc())
            .limit(20)
        ).all()
    )

    for diff in DIFFICULTY_FALLBACK_ORDER[target_diff]:
        candidates = [q for q in available if q.difficulty == diff]
        if not candidates:
            continue

        fresh_candidates = [q for q in candidates if q.id not in recent_ids]
        pool = fresh_candidates if fresh_candidates else candidates
        chosen = random.choice(pool)

        if diff == target_diff:
            reason = (
                f"Selected {diff} difficulty based on estimated mastery of "
                f"{round(mastery * 100)}%."
            )
        else:
            reason = (
                f"No {target_diff} questions were available; fell back to nearest "
                f"available {diff} difficulty."
            )
        return chosen, target_diff, diff, reason

    # Defensive fallback if an unexpected difficulty label exists
    chosen = random.choice(available)
    return chosen, target_diff, chosen.difficulty, "Selected available question."
