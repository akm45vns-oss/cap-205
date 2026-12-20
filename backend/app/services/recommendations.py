"""
Personalised Learning Recommendation Service (Phase 4).

Prioritises:
1. Previously attempted topics with low estimated mastery (< 40%).
2. Unattempted topics needing an initial assessment.
3. Topics with moderate mastery (40% to < 75%) requiring additional practice.
4. Strong topics (>= 75%) for challenge/review.
"""

from typing import List

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.ml.bkt import (
    DIFFICULTY_THRESHOLD_HARD,
    DIFFICULTY_THRESHOLD_MEDIUM,
    recommend_difficulty,
)
from app.services.quiz_engine import available_for_practice
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Question, StudentMastery


def build_student_recommendations(db: Session, student_id: int) -> List[dict]:
    """
    Build a prioritised list of topic practice recommendations for a student
    using actual enrollment and StudentMastery records.
    """
    enrolled_course_ids = list(
        db.scalars(
            select(Enrollment.course_id).where(
                Enrollment.student_id == student_id,
                Enrollment.status == "approved",
            )
        ).all()
    )
    enrolled_course_ids.extend(db.scalars(select(Course.id).where(Course.is_public.is_(True))))

    topics = list(
        db.scalars(
            select(Topic)
            .where(Topic.course_id.in_(enrolled_course_ids))
            .options(selectinload(Topic.course))
            .order_by(Topic.course_id.asc(), Topic.id.asc())
        ).all()
    )

    mastery_rows = list(
        db.scalars(
            select(StudentMastery).where(StudentMastery.student_id == student_id)
        ).all()
    )
    mastery_by_topic = {m.topic_id: m for m in mastery_rows}

    items: List[dict] = []
    question_counts = dict(db.execute(
        select(Question.topic_id, func.count(Question.id))
        .where(Question.topic_id.in_([t.id for t in topics]), available_for_practice()).group_by(Question.topic_id)
    ).all())
    for topic in topics:
        q_count = question_counts.get(topic.id, 0)
        if q_count == 0:
            continue

        sm = mastery_by_topic.get(topic.id)
        if not sm or sm.total_attempts == 0:
            category = "unattempted"
            priority = 2
            mastery_prob = None
            rec_diff = "easy"
            reason = "Not attempted yet — start an initial adaptive assessment."
        elif sm.mastery_probability < DIFFICULTY_THRESHOLD_MEDIUM:
            category = "weak"
            priority = 1
            mastery_prob = sm.mastery_probability
            rec_diff = recommend_difficulty(mastery_prob)
            reason = (
                f"Low estimated mastery ({round(mastery_prob * 100)}%). "
                "Practice Easy questions to build foundational confidence."
            )
        elif sm.mastery_probability < DIFFICULTY_THRESHOLD_HARD:
            category = "moderate"
            priority = 3
            mastery_prob = sm.mastery_probability
            rec_diff = recommend_difficulty(mastery_prob)
            reason = (
                f"Moderate estimated mastery ({round(mastery_prob * 100)}%). "
                "Continue with Medium questions to reach mastery."
            )
        else:
            category = "strong"
            priority = 4
            mastery_prob = sm.mastery_probability
            rec_diff = recommend_difficulty(mastery_prob)
            reason = (
                f"Strong estimated mastery ({round(mastery_prob * 100)}%). "
                "Try Hard questions to reinforce mastery."
            )

        items.append(
            {
                "priority": priority,
                "topic_id": topic.id,
                "topic_title": topic.title,
                "course_id": topic.course_id,
                "course_title": topic.course.title,
                "category": category,
                "mastery_probability": mastery_prob,
                "total_attempts": sm.total_attempts if sm else 0,
                "correct_attempts": sm.correct_attempts if sm else 0,
                "recommended_difficulty": rec_diff,
                "reason": reason,
            }
        )

    items.sort(
        key=lambda x: (
            x["priority"],
            x["mastery_probability"] if x["mastery_probability"] is not None else 0.0,
        )
    )
    return items
