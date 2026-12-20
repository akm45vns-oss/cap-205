r"""
Repeatable database seed script for demonstration accounts and sample courses.
Creates:
- 3 demo accounts (student@als.test, teacher@als.test, admin@als.test)
- Outside production only, 3 sample courses with 9 topics, 135 MCQs
  and a demo student enrollment in each course.

Run from repository root:
    $env:PYTHONPATH="backend"; .\.venv\Scripts\python.exe -m app.seed
"""

from sqlalchemy import select

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import Question, QuestionOption
from app.models.user import User
from app.seed_data import SAMPLE_COURSES
from app.utils.security import hash_password


def seed_demo_users() -> dict[str, int]:
    """Create demonstration student, teacher, and admin accounts idempotently."""
    settings = get_settings()
    init_db()

    demo_accounts = [
        {
            "full_name": "Demo Student",
            "email": "student@als.test",
            "password": settings.demo_student_password,
            "role": "student",
        },
        {
            "full_name": "Demo Teacher",
            "email": "teacher@als.test",
            "password": settings.demo_teacher_password,
            "role": "teacher",
        },
        {
            "full_name": "System Administrator",
            "email": "admin@als.test",
            "password": settings.demo_admin_password,
            "role": "admin",
        },
    ]

    user_ids_by_email: dict[str, int] = {}
    with SessionLocal() as db:
        for account in demo_accounts:
            existing = db.scalar(select(User).where(User.email == account["email"]))
            if existing:
                print(f"[SKIP] {account['email']} ({existing.role}) already exists.")
                user_ids_by_email[account["email"]] = existing.id
                continue

            user = User(
                full_name=account["full_name"],
                email=account["email"],
                password_hash=hash_password(account["password"]),
                role=account["role"],
                is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"[CREATED] {account['email']} ({account['role']})")
            user_ids_by_email[account["email"]] = user.id

    return user_ids_by_email


def seed_sample_courses_and_questions(teacher_id: int, student_id: int) -> None:
    """Create 3 sample courses, 9 topics, 135 MCQs, and enroll the demo student idempotently."""
    created_courses = 0
    created_topics = 0
    created_questions = 0
    created_enrollments = 0

    with SessionLocal() as db:
        for course_data in SAMPLE_COURSES:
            course = db.scalar(
                select(Course).where(
                    Course.title == course_data["title"],
                    Course.teacher_id == teacher_id,
                )
            )
            if not course:
                course = Course(
                    title=course_data["title"],
                    description=course_data["description"],
                    teacher_id=teacher_id,
                )
                db.add(course)
                db.commit()
                db.refresh(course)
                created_courses += 1

            # Enroll demo student idempotently
            existing_enr = db.scalar(
                select(Enrollment).where(
                    Enrollment.student_id == student_id,
                    Enrollment.course_id == course.id,
                )
            )
            if not existing_enr:
                db.add(Enrollment(student_id=student_id, course_id=course.id, status="approved"))
                db.commit()
                created_enrollments += 1

            for topic_data in course_data["topics"]:
                topic = db.scalar(
                    select(Topic).where(
                        Topic.course_id == course.id,
                        Topic.title == topic_data["title"],
                    )
                )
                if not topic:
                    topic = Topic(
                        course_id=course.id,
                        title=topic_data["title"],
                        description=topic_data["description"],
                    )
                    db.add(topic)
                    db.commit()
                    db.refresh(topic)
                    created_topics += 1

                for q_data in topic_data["questions"]:
                    existing_q = db.scalar(
                        select(Question).where(
                            Question.topic_id == topic.id,
                            Question.question_text == q_data["question_text"],
                        )
                    )
                    if existing_q:
                        continue

                    question = Question(
                        topic_id=topic.id,
                        question_text=q_data["question_text"],
                        difficulty=q_data["difficulty"],
                        explanation=q_data["explanation"],
                    )
                    for idx, opt_text in enumerate(q_data["options"]):
                        question.options.append(
                            QuestionOption(
                                option_text=opt_text,
                                is_correct=(idx == q_data["correct_index"]),
                            )
                        )
                    db.add(question)
                    created_questions += 1

                db.commit()

    print(
        f"[SEED SUMMARY] Courses created: {created_courses}, "
        f"Topics created: {created_topics}, "
        f"Questions created: {created_questions}, "
        f"Enrollments created: {created_enrollments}"
    )


def main() -> None:
    user_ids = seed_demo_users()
    if get_settings().app_env.strip().lower() in {"production", "prod"}:
        # Production classrooms are managed by teachers and the syllabus importer.
        return

    seed_sample_courses_and_questions(
        teacher_id=user_ids["teacher@als.test"],
        student_id=user_ids["student@als.test"],
    )


if __name__ == "__main__":
    main()
