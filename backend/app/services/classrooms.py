"""Resolve a student's practice context before exposing content or recording work."""

from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ml.bkt import DEFAULT_P_L0, update_mastery
from app.models.assessment import QuestionSet
from app.models.course import Classroom, ClassroomCourse, ClassroomQuestionSet, Course, Enrollment, Topic
from app.models.quiz import Attempt, QuizSession, StudentMastery


def require_classroom(db: Session, course: Course) -> Classroom:
    classroom = None if course.is_public else db.get(Classroom, course.id)
    if classroom is None:
        raise HTTPException(404, "Classroom not found")
    return classroom


def practice_context(
    db: Session, student_id: int, course: Course, classroom_id: int | None,
    question_set_id: int | None = None,
) -> int | None:
    """Legacy private URLs imply their own class. Public URLs default to self-study."""
    if not course.is_public:
        if classroom_id is not None and classroom_id != course.id:
            raise HTTPException(403, "This material belongs to a different classroom")
        classroom_id = course.id
    if classroom_id is None:
        return None

    approved = db.scalar(
        select(Enrollment.id)
        .join(Classroom, Classroom.id == Enrollment.course_id)
        .where(
            Enrollment.course_id == classroom_id, Enrollment.student_id == student_id,
            Enrollment.status == "approved",
        )
    )
    if not approved:
        raise HTTPException(403, "Teacher approval is required to access this classroom")
    if not course.is_public or db.get(ClassroomCourse, (classroom_id, course.id)):
        return classroom_id
    if question_set_id and db.get(ClassroomQuestionSet, (classroom_id, question_set_id)):
        return classroom_id
    raise HTTPException(403, "This material is not assigned to your classroom")


def assigned_course_ids(classroom_id: int):
    return select(ClassroomCourse.course_id).where(ClassroomCourse.classroom_id == classroom_id)


def visible_sets(course: Course):
    """The class's custom sets plus live links. Individual assignments confer no topic access."""
    own = QuestionSet.course_id == course.id
    if course.is_public:
        return own
    linked = or_(
        QuestionSet.course_id.in_(assigned_course_ids(course.id)),
        QuestionSet.id.in_(
            select(ClassroomQuestionSet.question_set_id)
            .where(ClassroomQuestionSet.classroom_id == course.id)
        ),
    )
    return or_(own, linked & QuestionSet.is_published.is_(True) & QuestionSet.course.has(is_public=True))


@dataclass(frozen=True)
class ReportTopic:
    id: int
    title: str
    course: Course  # classroom content, not the public source

    @property
    def course_id(self) -> int:
        return self.course.id


@dataclass
class ClassProgress:
    total_attempts: int = 0
    correct_attempts: int = 0
    mastery_probability: float = DEFAULT_P_L0


def classroom_progress(db: Session, courses: list[Course]):
    """Shared input to the teacher heatmap and support reports.

    Private topics belong to exactly one class. For public topics a student's
    personal BKT estimate also includes self-study, so replay only responses
    recorded in each approved class. Never use personal mastery as a prior.
    """
    by_id = {course.id: course for course in courses}
    own = db.scalars(select(Topic).where(Topic.course_id.in_(by_id)).order_by(Topic.id))
    topics = [ReportTopic(t.id, t.title, by_id[t.course_id]) for t in own]
    progress = {}
    private = db.execute(
        select(StudentMastery, Topic.course_id)
        .join(Topic, Topic.id == StudentMastery.topic_id)
        .join(Enrollment, (Enrollment.student_id == StudentMastery.student_id)
              & (Enrollment.course_id == Topic.course_id))
        .where(Topic.course_id.in_(by_id), Enrollment.status == "approved")
    )
    for sm, room_id in private:
        progress[sm.student_id, room_id, sm.topic_id] = sm

    linked = db.execute(
        select(Topic, ClassroomCourse.classroom_id)
        .join(ClassroomCourse, ClassroomCourse.course_id == Topic.course_id)
        .where(ClassroomCourse.classroom_id.in_(by_id))
        .order_by(ClassroomCourse.classroom_id, Topic.id)
    )
    for topic, room_id in linked:
        topics.append(ReportTopic(topic.id, topic.title, by_id[room_id]))
    responses = db.execute(
        select(QuizSession.student_id, QuizSession.classroom_id, QuizSession.topic_id,
               Attempt.is_correct)
        .join(Attempt, Attempt.quiz_session_id == QuizSession.id)
        .join(Topic, Topic.id == QuizSession.topic_id)
        .join(ClassroomCourse, (ClassroomCourse.classroom_id == QuizSession.classroom_id)
              & (ClassroomCourse.course_id == Topic.course_id))
        .join(Enrollment, (Enrollment.student_id == QuizSession.student_id)
              & (Enrollment.course_id == QuizSession.classroom_id))
        .where(QuizSession.classroom_id.in_(by_id), Enrollment.status == "approved")
        .order_by(Attempt.id)
    )
    for student_id, room_id, topic_id, correct in responses:
        sm = progress.setdefault((student_id, room_id, topic_id), ClassProgress())
        sm.total_attempts += 1
        sm.correct_attempts += int(correct)
        sm.mastery_probability = update_mastery(sm.mastery_probability, is_correct=correct)
    return topics, progress
