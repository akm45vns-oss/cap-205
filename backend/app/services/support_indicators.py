"""
Live Student Learning Support Indicators (Phase 5).

Computes transparent, rule-based learning support indicators from actual
platform records (BKT mastery, quiz accuracy, attempt count, recent activity)
scoped strictly to the authenticated teacher's courses.

Important: These are rule-based platform indicators, NOT OULAD ML dropout predictions.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ml.bkt import DIFFICULTY_THRESHOLD_MEDIUM
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Attempt, StudentMastery
from app.models.user import User

MIN_ATTEMPTS_FOR_SUPPORT = 3


def build_teacher_support_indicators(db: Session, teacher_id: int) -> list[dict]:
    """
    Build live learning support records for every student enrolled in
    courses owned by `teacher_id`.
    """
    courses = list(
        db.scalars(
            select(Course).where(Course.teacher_id == teacher_id).order_by(Course.id.asc())
        ).all()
    )
    if not courses:
        return []

    course_ids = [c.id for c in courses]
    topics = list(
        db.scalars(
            select(Topic)
            .where(Topic.course_id.in_(course_ids))
            .options(selectinload(Topic.course))
        ).all()
    )
    topic_ids = [t.id for t in topics]

    enrollments = list(
        db.scalars(
            select(Enrollment)
            .where(
                Enrollment.course_id.in_(course_ids),
                Enrollment.status == "approved",
            )
            .options(selectinload(Enrollment.student))
        ).all()
    )

    students_by_id: dict[int, User] = {}
    enrolled_courses_by_student: dict[int, set[int]] = {}
    for enr in enrollments:
        students_by_id[enr.student_id] = enr.student
        enrolled_courses_by_student.setdefault(enr.student_id, set()).add(enr.course_id)

    mastery_rows = (
        list(
            db.scalars(
                select(StudentMastery).where(StudentMastery.topic_id.in_(topic_ids))
            ).all()
        )
        if topic_ids
        else []
    )
    mastery_by_key = {(m.student_id, m.topic_id): m for m in mastery_rows}

    from app.models.quiz import Question

    teacher_attempts = (
        list(
            db.scalars(
                select(Attempt)
                .join(Question, Attempt.question_id == Question.id)
                .where(Question.topic_id.in_(topic_ids))
                .order_by(Attempt.attempted_at.desc())
            ).all()
        )
        if topic_ids
        else []
    )
    last_active_by_student: dict[int, str] = {}
    for att in teacher_attempts:
        if att.student_id not in last_active_by_student:
            last_active_by_student[att.student_id] = att.attempted_at.isoformat()

    support_list: list[dict] = []
    for student_id, student in sorted(students_by_id.items(), key=lambda x: x[1].full_name):
        student_course_ids = enrolled_courses_by_student.get(student_id, set())
        student_topics = [t for t in topics if t.course_id in student_course_ids]

        total_attempts = 0
        correct_attempts = 0
        attempted_masteries: list[float] = []
        weak_topics: list[dict] = []
        repeated_incorrect_topics: list[str] = []

        for topic in student_topics:
            sm = mastery_by_key.get((student_id, topic.id))
            if not sm or sm.total_attempts == 0:
                continue

            total_attempts += sm.total_attempts
            correct_attempts += sm.correct_attempts
            attempted_masteries.append(sm.mastery_probability)

            incorrect_count = sm.total_attempts - sm.correct_attempts
            if sm.mastery_probability < DIFFICULTY_THRESHOLD_MEDIUM:
                weak_topics.append(
                    {
                        "topic_id": topic.id,
                        "topic_title": topic.title,
                        "course_title": topic.course.title,
                        "mastery_probability": round(sm.mastery_probability, 4),
                    }
                )
            if incorrect_count >= 3:
                repeated_incorrect_topics.append(topic.title)

        avg_mastery = (
            round(sum(attempted_masteries) / len(attempted_masteries), 4)
            if attempted_masteries
            else None
        )
        accuracy_pct = (
            round((correct_attempts / total_attempts) * 100, 1)
            if total_attempts > 0
            else None
        )

        indicators: list[str] = []
        if total_attempts < MIN_ATTEMPTS_FOR_SUPPORT:
            support_status = "Insufficient data"
            indicators.append(
                f"Only {total_attempts} attempt(s) recorded (minimum {MIN_ATTEMPTS_FOR_SUPPORT} needed for support evaluation)."
            )
        else:
            if weak_topics:
                indicators.append(
                    f"Low estimated mastery (< 40%) in {len(weak_topics)} topic(s)."
                )
            if accuracy_pct is not None and accuracy_pct < 50.0:
                indicators.append(f"Low quiz accuracy ({accuracy_pct}%).")
            if repeated_incorrect_topics:
                indicators.append(
                    "Repeated incorrect answers in: " + ", ".join(repeated_incorrect_topics)
                )

            if indicators:
                support_status = "Needs Support"
            elif avg_mastery is not None and avg_mastery < 0.75:
                support_status = "Developing"
                indicators.append("Moderate mastery — continue regular adaptive practice.")
            else:
                support_status = "On Track"
                indicators.append("Strong mastery across attempted topics.")

        remedial_topics = [
            f"{wt['course_title']}: {wt['topic_title']} ({round(wt['mastery_probability'] * 100)}%)"
            for wt in sorted(weak_topics, key=lambda item: item["mastery_probability"])
        ]

        support_list.append(
            {
                "student_id": student_id,
                "student_name": student.full_name,
                "student_email": student.email,
                "total_attempts": total_attempts,
                "accuracy_percentage": accuracy_pct,
                "average_mastery": avg_mastery,
                "last_activity_at": last_active_by_student.get(student_id),
                "support_status": support_status,
                "indicators": indicators,
                "recommended_remedial_topics": remedial_topics,
                "source_label": "Platform Rule-Based Support Indicator (not OULAD ML)",
            }
        )

    return support_list
