import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import seed_from_syllabus as seeder


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("CS101 Introduction to Computing", "Introduction to Computing"),
        ("MATH-204A Linear Algebra", "Linear Algebra"),
        ("Plain Course Title", "Plain Course Title"),
    ],
)
def test_strip_course_codes(raw, expected):
    assert seeder.strip_course_codes(raw).strip() == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1", 1),
        ("IV", 4),
        ("ix", 9),
    ],
)
def test_roman_or_int(raw, expected):
    assert seeder.roman_or_int(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Beginner", "Easy"),
        ("foundation", "Easy"),
        ("Expert Level", "Advanced"),
        ("anything else", "Intermediate"),
    ],
)
def test_normalize_difficulty_level(raw, expected):
    assert seeder.normalize_difficulty_level(raw) == expected


def test_normalize_pg_url():
    assert seeder.normalize_pg_url("postgres://u:p@h/db").startswith("postgresql://")
    assert seeder.normalize_pg_url("postgresql+psycopg://u:p@h/db").startswith("postgresql://")


def test_parse_duration_seconds():
    assert seeder.parse_duration_seconds("12.5") == pytest.approx(12.5)
    assert seeder.parse_duration_seconds("1m30s") == pytest.approx(90.0)
    assert seeder.parse_duration_seconds("500ms") == pytest.approx(0.5)


def test_validate_questions_filters_invalid_and_deduplicates():
    valid_q = lambda stem, diff="medium": {
        "question_text": stem,
        "difficulty": diff,
        "explanation": "A sufficiently detailed explanation.",
        "options": ["Alpha", "Beta", "Gamma", "Delta"],
        "correct_index": 1,
    }

    raw_items = [
        valid_q("What is the time complexity of binary search?", "easy"),
        # Duplicate stem (case/whitespace insensitive) -> dropped
        valid_q("  what is the time complexity of binary search? ", "easy"),
        # Boolean correct_index -> dropped
        {**valid_q("Boolean index should be rejected here?"), "correct_index": True},
        # Duplicate option (case-insensitive) -> dropped
        {**valid_q("Duplicate options should be rejected here?"), "options": ["One", "one", "Two", "Three"]},
        # Unknown difficulty -> coerced to medium (2 marks)
        valid_q("How does a hash table resolve collisions?", "extreme"),
        valid_q("Explain the difference between BFS and DFS.", "hard"),
    ]

    cleaned = seeder.validate_questions(raw_items, expected_min=3)
    assert len(cleaned) == 3
    difficulties = {item["difficulty"] for item in cleaned}
    assert difficulties == {"easy", "medium", "hard"}
