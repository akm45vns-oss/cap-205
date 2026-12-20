#!/usr/bin/env python3
"""
Automated Syllabus-to-Course & Question Set Seeder for Adaptive Learning System.

Target database: Supabase PostgreSQL (or any PostgreSQL database with the
platform's schema: users, courses, topics, questions, question_options,
question_sets, question_set_items, enrollments).

Features:
- Clean text extraction and unit splitting from syllabus PDFs via pypdf.
- Strict course naming: strips university course codes (e.g., CAP392, CAB114)
  and generates descriptive titles paired with a difficulty level
  ("Easy", "Intermediate", or "Advanced").
- 3-key Groq API Key Pool Manager supporting up to 3 concurrent workers,
  automatic failover/key-switching on HTTP 429, Retry-After and Groq
  rate-limit header parsing, exponential backoff with jitter, and daily quota
  (TPD/RPD) detection.
- Structured JSON output mode compatible with Groq reasoning models
  (default: openai/gpt-oss-120b with reasoning_format="hidden" and
  reasoning_effort="low"; llama-3.3-70b-versatile was deprecated on Groq free tier).
- Two-layer idempotency & checkpointing:
  1. Persistent PostgreSQL table (syllabus_seed_state, RLS enabled) keyed by
     (pdf_sha256, unit_key) so interrupted GitHub Actions runs resume cleanly
     without duplicating courses, topics, questions, or question sets.
  2. Local JSON checkpoint file (state/checkpoint.json) exported as an artifact.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import secrets
import string
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from pypdf import PdfReader

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None  # Allows --offline-dry-run without database drivers.
    dict_row = None

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
VALID_LEVELS = ("Easy", "Intermediate", "Advanced")
VALID_DIFFICULTIES = ("easy", "medium", "hard")
MARKS_BY_DIFFICULTY = {"easy": 1.0, "medium": 2.0, "hard": 3.0}
CODE_ALPHABET = string.ascii_uppercase + string.digits

# Matches typical university course codes such as CAP392, CSE101, CAB-213A.
COURSE_CODE_RE = re.compile(
    r"\b(?:[A-Z]{2,5})\s*[-_/]?\s*(\d{3,4}[A-Z]?)\b"
)
# Matches unit/module headings such as "Unit I", "UNIT 2", "Module III:".
UNIT_HEADING_RE = re.compile(
    r"^\s*(?:Unit|Module|Chapter)\s+([IVXLCDM]+|\d+)\b\s*[:\-–.]?\s*(.*)$",
    re.IGNORECASE,
)
# Lines marking the end of syllabus unit descriptions.
UNIT_STOP_RE = re.compile(
    r"^\s*(?:"
    r"CO\d+\s*::"
    r"|Through\s+this\s+course"
    r"|Text\s*Books?\s*:"
    r"|References?\s*:"
    r"|Suggested\s+Readings?\s*:"
    r"|List\s+of\s+Practicals"
    r"|Practical\s*$"
    r"|Course\s+Outcomes?\s*:"
    r"|L\s*:\s*\d+\s+T\s*:\s*\d+"
    r"|Session\s+\d{4}"
    r")",
    re.IGNORECASE,
)

ROMAN_MAP = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def roman_or_int(token: str) -> int:
    token = token.strip().upper()
    if token.isdigit():
        return int(token)
    total = 0
    prev = 0
    for ch in reversed(token):
        val = ROMAN_MAP.get(ch, 0)
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    return total if total > 0 else 0


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_pg_url(raw_url: str) -> str:
    """Ensure libpq/psycopg v3 compatible URL scheme."""
    url = raw_url.strip()
    if url.startswith("postgresql+psycopg://"):
        return url.replace("postgresql+psycopg://", "postgresql://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def generate_class_code(length: int = 6) -> str:
    return "CLS-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def strip_course_codes(text: str) -> str:
    """Remove university course codes (e.g., CAP392:, CSE-101) from text."""
    # Remove leading "CODE:" header prefixes cleanly first.
    cleaned = re.sub(
        r"\b[A-Z]{2,5}\s*[-_/]?\s*\d{3,4}[A-Z]?\s*[:\-–]\s*",
        "",
        text,
    )
    cleaned = COURSE_CODE_RE.sub("", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def normalize_difficulty_level(raw: str) -> str:
    val = (raw or "").strip().lower()
    if any(k in val for k in ("easy", "beginner", "basic", "intro", "foundat")):
        return "Easy"
    if any(k in val for k in ("adv", "hard", "expert", "master", "senior")):
        return "Advanced"
    return "Intermediate"


def enforce_clean_course_title(base_title: str, level: str) -> str:
    """
    Guarantee the final course title has no university course code and ends
    with exactly one difficulty tag ("Easy", "Intermediate", or "Advanced").
    """
    norm_level = normalize_difficulty_level(level)
    cleaned = strip_course_codes(base_title or "")
    cleaned = re.sub(r"^[\s:\-–,]+|[\s:\-–,]+$", "", cleaned)
    # Remove any trailing duplicate difficulty words so we attach exactly one.
    cleaned = re.sub(
        r"\s*(?:[-–:(]?\s*(?:easy|beginner|basic|intermediate|moderate|medium|advanced|hard)\s*[)]?)\s*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = "Core Subject"
    # Keep within courses.title VARCHAR(150).
    max_base_len = 150 - len(norm_level) - 1
    if len(cleaned) > max_base_len:
        cleaned = cleaned[:max_base_len].rstrip(" -:,")
    return f"{cleaned} {norm_level}"


def parse_duration_seconds(raw_value: str | None) -> float | None:
    """Parse HTTP Retry-After seconds or Groq strings like '1m12.5s' / '850ms'."""
    if not raw_value:
        return None
    s = raw_value.strip().lower()
    try:
        return max(0.0, float(s))
    except ValueError:
        pass
    total = 0.0
    matched = False
    for amount, unit in re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", s):
        matched = True
        val = float(amount)
        if unit == "ms":
            total += val / 1000.0
        elif unit == "s":
            total += val
        elif unit == "m":
            total += val * 60.0
        elif unit == "h":
            total += val * 3600.0
    return total if matched else None


# ---------------------------------------------------------------------------
# PDF Parsing & Unit Splitting
# ---------------------------------------------------------------------------


@dataclass
class ParsedUnit:
    unit_number: int
    unit_key: str
    raw_heading: str
    content: str


@dataclass
class ParsedSyllabus:
    pdf_path: Path
    pdf_hash: str
    header_hint: str
    outcomes_text: str
    full_overview_text: str
    units: list[ParsedUnit]


def extract_syllabus(pdf_path: Path) -> ParsedSyllabus:
    """Extract clean text, course outcomes, and individual units from a syllabus PDF."""
    pdf_hash = sha256_file(pdf_path)
    reader = PdfReader(str(pdf_path))
    raw_pages = [(page.extract_text() or "") for page in reader.pages]
    raw_text = "\n".join(raw_pages)

    # Normalize line endings and collapse blank noise lines.
    lines: list[str] = []
    for raw_line in raw_text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        lines.append(line)

    # First meaningful non-code line acts as a gentle hint (course code stripped).
    header_hint = strip_course_codes(lines[0]) if lines else pdf_path.stem
    header_hint = re.sub(r"\s+", " ", header_hint).strip(" :–-")

    outcomes_lines: list[str] = []
    units: list[ParsedUnit] = []
    current_num = 0
    current_heading = ""
    current_buf: list[str] = []
    in_outcomes = False
    in_unit = False

    def flush_unit() -> None:
        nonlocal current_num, current_heading, current_buf, in_unit
        if not in_unit:
            return
        body = strip_course_codes(" ".join(current_buf))
        body = re.sub(r"\s+", " ", body).strip()
        if body:
            heading = strip_course_codes(current_heading) or f"Module {current_num}"
            units.append(
                ParsedUnit(
                    unit_number=current_num,
                    unit_key=f"unit-{current_num}",
                    raw_heading=heading,
                    content=body[:2800],  # Keep safely within free-tier TPM limits.
                )
            )
        current_num = 0
        current_heading = ""
        current_buf = []
        in_unit = False

    for line in lines:
        m_unit = UNIT_HEADING_RE.match(line)
        if m_unit:
            flush_unit()
            in_outcomes = False
            in_unit = True
            current_num = roman_or_int(m_unit.group(1)) or (len(units) + 1)
            current_heading = m_unit.group(2).strip()
            continue

        if re.match(r"^Course\s+Outcomes?\s*:", line, re.IGNORECASE):
            flush_unit()
            in_outcomes = True
            continue

        if re.match(r"^CO\d+\s*::", line, re.IGNORECASE):
            flush_unit()
            outcomes_lines.append(strip_course_codes(line))
            in_outcomes = True
            continue

        if UNIT_STOP_RE.match(line):
            flush_unit()
            in_outcomes = False
            continue

        if in_unit:
            # If the unit started with an empty heading line, take the first "Title : ..." prefix.
            if not current_heading and ":" in line:
                left, right = line.split(":", 1)
                if 2 <= len(left.strip()) <= 80:
                    current_heading = left.strip()
                    if right.strip():
                        current_buf.append(right.strip())
                    continue
            current_buf.append(line)
        elif in_outcomes:
            outcomes_lines.append(strip_course_codes(line))

    flush_unit()

    # Fallback if a PDF does not use "Unit I / Module 1" headings.
    if not units:
        cleaned_full = strip_course_codes(" ".join(lines))
        chunk_size = 1800
        for idx, start in enumerate(range(0, min(len(cleaned_full), 7200), chunk_size), start=1):
            chunk = cleaned_full[start : start + chunk_size].strip()
            if chunk:
                units.append(
                    ParsedUnit(
                        unit_number=idx,
                        unit_key=f"unit-{idx}",
                        raw_heading=f"Module {idx}",
                        content=chunk,
                    )
                )

    # Deduplicate unit_key if PDF repeats a unit label.
    seen_keys: dict[str, int] = {}
    for u in units:
        count = seen_keys.get(u.unit_key, 0)
        seen_keys[u.unit_key] = count + 1
        if count > 0:
            u.unit_key = f"{u.unit_key}-{count + 1}"

    outcomes_text = " ".join(outcomes_lines)[:900]
    overview_parts = [f"Syllabus Subject Hint: {header_hint}"]
    if outcomes_text:
        overview_parts.append(f"Outcomes: {outcomes_text}")
    for u in units:
        overview_parts.append(f"Unit {u.unit_number} ({u.raw_heading}): {u.content[:350]}")
    overview_text = strip_course_codes("\n".join(overview_parts))[:3200]

    return ParsedSyllabus(
        pdf_path=pdf_path,
        pdf_hash=pdf_hash,
        header_hint=header_hint,
        outcomes_text=outcomes_text,
        full_overview_text=overview_text,
        units=units,
    )


# ---------------------------------------------------------------------------
# Groq 3-Key Pool Manager
# ---------------------------------------------------------------------------


class QuotaExhaustedError(RuntimeError):
    """Raised when all API keys in the pool have exhausted their daily quota."""


@dataclass
class KeySlot:
    label: str
    api_key: str
    min_interval_sec: float = 2.5
    cooldown_until: float = 0.0
    daily_exhausted: bool = False
    last_used_at: float = 0.0
    requests_made: int = 0
    rate_limits_hit: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)


class GroqKeyPool:
    """
    Thread-safe Groq API key pool with:
    - Preferred per-worker key affinity (3 workers -> 3 keys in parallel).
    - Immediate failover to another non-cooling key on HTTP 429.
    - Exponential backoff with jitter and Retry-After / reset-header respect.
    - Daily quota (TPD/RPD) exhaustion tracking so dead keys are skipped.
    """

    def __init__(
        self,
        api_keys: list[tuple[str, str]],
        model: str = DEFAULT_GROQ_MODEL,
        min_interval_sec: float = 2.5,
        timeout_sec: float = 90.0,
        max_attempts: int = 10,
    ) -> None:
        if not api_keys:
            raise ValueError("No Groq API keys provided.")
        self.slots = [
            KeySlot(label=label, api_key=key, min_interval_sec=min_interval_sec)
            for label, key in api_keys
        ]
        self.model = model
        self.timeout_sec = timeout_sec
        self.max_attempts = max_attempts
        self._rr_lock = threading.Lock()
        self._rr_cursor = 0
        self._reasoning_supported: bool | None = None
        self._client = httpx.Client(timeout=timeout_sec)

    def close(self) -> None:
        self._client.close()

    def _pick_slot(self, preferred_index: int | None) -> tuple[KeySlot, float]:
        now = time.monotonic()
        n = len(self.slots)

        with self._rr_lock:
            if all(s.daily_exhausted for s in self.slots):
                raise QuotaExhaustedError("All Groq API keys exhausted their daily quota (TPD/RPD).")

            order: list[int] = []
            if preferred_index is not None:
                order.append(preferred_index % n)
            for offset in range(n):
                idx = (self._rr_cursor + offset) % n
                if idx not in order:
                    order.append(idx)
            self._rr_cursor = (self._rr_cursor + 1) % n

        best_slot: KeySlot | None = None
        best_wait = float("inf")

        for idx in order:
            slot = self.slots[idx]
            if slot.daily_exhausted:
                continue
            ready_at = max(slot.cooldown_until, slot.last_used_at + slot.min_interval_sec)
            wait = max(0.0, ready_at - now)
            if wait == 0.0:
                return slot, 0.0
            if wait < best_wait:
                best_wait = wait
                best_slot = slot

        if best_slot is None:
            raise QuotaExhaustedError("No available Groq API keys remain.")
        return best_slot, best_wait

    def _mark_rate_limited(self, slot: KeySlot, resp: httpx.Response, attempt: int) -> None:
        body_text = ""
        try:
            body_text = resp.text.lower()
        except Exception:
            pass

        is_daily = any(
            marker in body_text
            for marker in ("tokens per day", "requests per day", "per day (tpd)", "per day (rpd)")
        )
        slot.rate_limits_hit += 1

        if is_daily:
            slot.daily_exhausted = True
            slot.cooldown_until = time.monotonic() + 3600.0
            log(f"[KEY {slot.label}] Daily quota exhausted — switching to remaining keys.")
            return

        retry_after = parse_duration_seconds(resp.headers.get("retry-after"))
        reset_tokens = parse_duration_seconds(resp.headers.get("x-ratelimit-reset-tokens"))
        # Groq's x-ratelimit-reset-requests tracks the daily window even on TPM limits.
        header_wait = max(retry_after or 0.0, reset_tokens or 0.0)
        backoff = (2.0 ** min(attempt, 5)) + random.uniform(0.4, 1.8)
        cooldown = min(90.0, max(header_wait + 0.5, backoff))
        slot.cooldown_until = time.monotonic() + cooldown
        log(f"[KEY {slot.label}] HTTP 429 rate limit — cooling down for {cooldown:.1f}s and rotating.")

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        preferred_key_index: int | None = None,
        max_completion_tokens: int = 3600,
        temperature: float = 0.3,
    ) -> dict[str, Any]:
        """Call Groq chat completions with JSON mode, automatic failover, and parsing."""
        last_error: Exception | None = None

        for attempt in range(self.max_attempts):
            slot, wait_sec = self._pick_slot(preferred_key_index)
            if wait_sec > 0:
                time.sleep(min(wait_sec, 65.0))

            with slot.lock:
                # Re-check spacing under slot lock to avoid simultaneous bursts.
                now = time.monotonic()
                gap = max(slot.cooldown_until, slot.last_used_at + slot.min_interval_sec) - now
                if gap > 0:
                    time.sleep(min(gap, 65.0))
                slot.last_used_at = time.monotonic()
                slot.requests_made += 1

            payload: dict[str, Any] = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "response_format": {"type": "json_object"},
                "temperature": temperature,
                "max_completion_tokens": max_completion_tokens,
            }
            use_reasoning = self._reasoning_supported is not False and (
                "gpt-oss" in self.model or "qwen" in self.model or "deepseek" in self.model
            )
            if use_reasoning:
                payload["reasoning_effort"] = "low"
                payload["reasoning_format"] = "hidden"

            try:
                resp = self._client.post(
                    GROQ_CHAT_URL,
                    headers={
                        "Authorization": f"Bearer {slot.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            except httpx.HTTPError as exc:
                last_error = exc
                sleep_s = min(30.0, (2.0 ** min(attempt, 4)) + random.uniform(0.3, 1.2))
                log(f"[KEY {slot.label}] Network error ({type(exc).__name__}); retrying in {sleep_s:.1f}s.")
                time.sleep(sleep_s)
                continue

            if resp.status_code == 429:
                self._mark_rate_limited(slot, resp, attempt)
                last_error = RuntimeError(f"HTTP 429 on {slot.label}")
                continue

            if resp.status_code == 400 and use_reasoning:
                err_lower = resp.text.lower()
                if "reasoning" in err_lower:
                    log(f"[MODEL] {self.model} does not accept reasoning params; disabling them.")
                    self._reasoning_supported = False
                    continue

            if resp.status_code in (401, 403):
                slot.daily_exhausted = True
                log(f"[KEY {slot.label}] Auth rejected (HTTP {resp.status_code}); disabling key.")
                last_error = RuntimeError(f"Invalid API key on {slot.label} (HTTP {resp.status_code})")
                continue

            if 500 <= resp.status_code < 600:
                last_error = RuntimeError(f"Groq HTTP {resp.status_code}")
                sleep_s = min(30.0, (2.0 ** min(attempt, 4)) + random.uniform(0.3, 1.2))
                log(f"[KEY {slot.label}] Server error HTTP {resp.status_code}; retrying in {sleep_s:.1f}s.")
                time.sleep(sleep_s)
                continue

            if resp.status_code != 200:
                snippet = resp.text[:300].replace(slot.api_key, "***")
                raise RuntimeError(f"Groq API error HTTP {resp.status_code}: {snippet}")

            data = resp.json()
            content = (
                data.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
                .strip()
            )
            try:
                parsed = json.loads(content)
                if not isinstance(parsed, dict):
                    raise ValueError("Top-level JSON must be an object.")
                return parsed
            except (json.JSONDecodeError, ValueError) as exc:
                last_error = exc
                log(f"[KEY {slot.label}] Invalid JSON ({exc}); retrying.")
                time.sleep(1.5)
                continue

        raise RuntimeError(f"Groq call failed after {self.max_attempts} attempts: {last_error}")

    def summary(self) -> str:
        return ", ".join(
            f"{s.label}: {s.requests_made} reqs ({s.rate_limits_hit} 429s"
            + (", daily limit hit" if s.daily_exhausted else "")
            + ")"
            for s in self.slots
        )


# ---------------------------------------------------------------------------
# Prompting & Validation
# ---------------------------------------------------------------------------


METADATA_SYSTEM_PROMPT = """You are a curriculum architect creating clean, online-study course metadata from a syllabus.

STRICT NAMING RULES:
1. NEVER include university course codes (e.g., CAP392, CAB114, CSE101, IT204) anywhere in course_title, base_title, or description.
2. NEVER mention university names, semester numbers, credit counts (L/T/P), or "Syllabus".
3. Analyze the syllabus topics, depth, and complexity to classify difficulty_level as exactly one of:
   - "Easy" (introductory fundamentals, basic concepts/syntax)
   - "Intermediate" (applied concepts, OOP/SQL/frontend/moderate depth)
   - "Advanced" (deep algorithms, optimization, CV/NLP, complex systems)
4. course_title MUST be concise and descriptive (2 to 5 words total) ending with difficulty_level, e.g.:
   - "Java Programming Intermediate"
   - "DBMS Easy"
   - "Applied AI Advanced"
   - "Front End Development Easy"
5. Return ONLY valid JSON matching this exact schema:
{
  "base_title": "Clean descriptive title without difficulty or code",
  "difficulty_level": "Easy" | "Intermediate" | "Advanced",
  "course_title": "<base_title> <difficulty_level>",
  "description": "Concise 2-sentence learner-focused course summary without course codes."
}"""


UNIT_SYSTEM_PROMPT = """You are an expert educator writing high-quality multiple-choice questions for an adaptive learning platform.

STRICT RULES:
1. Ground every question in the syllabus unit topics provided.
2. NEVER mention university course codes (e.g., CAP392, CSE101), unit numbers like "In Unit III", or "according to the syllabus".
3. Every question must be unique, technically accurate, non-repetitive, and clearly written.
4. Provide EXACTLY 4 distinct plausible options per question (no "All of the above" / "None of the above" crutches unless truly warranted).
5. "correct_index" MUST be an integer from 0 to 3 pointing to the single correct option.
6. Balance difficulties evenly across "easy", "medium", and "hard" as requested.
7. Include a crisp, accurate 1-2 sentence "explanation" for every question.
8. Return ONLY valid JSON matching this exact schema:
{
  "topic_title": "Clean concise module title (3-6 words, no course codes)",
  "topic_description": "One clear sentence summarizing what this module covers.",
  "questions": [
    {
      "question_text": "...",
      "difficulty": "easy" | "medium" | "hard",
      "options": ["opt A", "opt B", "opt C", "opt D"],
      "correct_index": 0,
      "explanation": "..."
    }
  ]
}"""


def validate_questions(raw_questions: Any, expected_min: int = 3) -> list[dict[str, Any]]:
    """Validate and deduplicate generated MCQs before inserting into PostgreSQL."""
    if not isinstance(raw_questions, list):
        return []

    valid: list[dict[str, Any]] = []
    seen_texts: set[str] = set()

    for item in raw_questions:
        if not isinstance(item, dict):
            continue
        q_text = strip_course_codes(str(item.get("question_text", "")).strip())
        explanation = strip_course_codes(str(item.get("explanation", "")).strip())
        difficulty = str(item.get("difficulty", "")).strip().lower()
        options = item.get("options")
        correct_idx = item.get("correct_index")

        if len(q_text) < 12 or len(explanation) < 10:
            continue
        if difficulty not in VALID_DIFFICULTIES:
            difficulty = "medium"
        if not isinstance(options, list) or len(options) != 4:
            continue
        clean_opts = [strip_course_codes(str(o).strip()) for o in options]
        if any(not o for o in clean_opts):
            continue
        if len({o.lower() for o in clean_opts}) != 4:
            continue
        if not isinstance(correct_idx, int) or isinstance(correct_idx, bool) or not (0 <= correct_idx <= 3):
            continue

        norm_key = re.sub(r"\s+", " ", q_text.lower())
        if norm_key in seen_texts:
            continue
        seen_texts.add(norm_key)

        valid.append(
            {
                "question_text": q_text,
                "difficulty": difficulty,
                "options": clean_opts,
                "correct_index": correct_idx,
                "explanation": explanation,
                "marks": MARKS_BY_DIFFICULTY[difficulty],
            }
        )

    if len(valid) < expected_min:
        return []
    return valid


def generate_course_metadata(
    pool: GroqKeyPool,
    syllabus: ParsedSyllabus,
    preferred_key_index: int,
) -> dict[str, str]:
    user_prompt = (
        f"Analyze the following syllabus content and generate clean course metadata.\n\n"
        f"{syllabus.full_overview_text}"
    )
    data = pool.chat_json(
        METADATA_SYSTEM_PROMPT,
        user_prompt,
        preferred_key_index=preferred_key_index,
        max_completion_tokens=700,
        temperature=0.2,
    )
    level = normalize_difficulty_level(str(data.get("difficulty_level", "Intermediate")))
    base_title = str(data.get("base_title") or data.get("course_title") or syllabus.header_hint)
    course_title = enforce_clean_course_title(base_title, level)
    desc = strip_course_codes(str(data.get("description") or "").strip())
    if not desc:
        desc = f"Structured {level.lower()}-level course covering core concepts and practical problem solving."
    return {
        "course_title": course_title,
        "difficulty_level": level,
        "description": desc[:600],
    }


def generate_unit_content(
    pool: GroqKeyPool,
    course_title: str,
    unit: ParsedUnit,
    questions_per_unit: int,
    preferred_key_index: int,
) -> dict[str, Any]:
    easy_n = questions_per_unit // 3
    hard_n = questions_per_unit // 3
    medium_n = questions_per_unit - easy_n - hard_n

    user_prompt = (
        f"Course: {course_title}\n"
        f"Module Hint: {unit.raw_heading}\n"
        f"Module Syllabus Content:\n{unit.content}\n\n"
        f"Generate EXACTLY {questions_per_unit} unique MCQs: "
        f"{easy_n} easy, {medium_n} medium, and {hard_n} hard."
    )

    last_count = 0
    for retry in range(2):
        data = pool.chat_json(
            UNIT_SYSTEM_PROMPT,
            user_prompt,
            preferred_key_index=(preferred_key_index + retry),
            max_completion_tokens=min(5000, max(2600, questions_per_unit * 340)),
            temperature=0.35 if retry == 0 else 0.25,
        )
        valid_qs = validate_questions(data.get("questions"), expected_min=max(3, questions_per_unit // 2))
        last_count = len(valid_qs)
        if valid_qs:
            raw_topic = strip_course_codes(str(data.get("topic_title") or unit.raw_heading)).strip(" :–-")
            if not raw_topic:
                raw_topic = f"Module {unit.unit_number}"
            topic_title = raw_topic[:145]
            topic_desc = strip_course_codes(str(data.get("topic_description") or "").strip())
            if not topic_desc:
                topic_desc = f"Key concepts and practice questions covering {topic_title}."
            return {
                "topic_title": topic_title,
                "topic_description": topic_desc[:400],
                "questions": valid_qs[:questions_per_unit],
            }

    raise RuntimeError(
        f"Unit {unit.unit_key} returned insufficient valid MCQs (got {last_count}) for '{course_title}'."
    )


# ---------------------------------------------------------------------------
# PostgreSQL Persistence & Checkpointing
# ---------------------------------------------------------------------------


def ensure_checkpoint_table(conn: Any) -> None:
    """Create the idempotency/checkpoint table and lock it down under Supabase RLS."""
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS public.syllabus_seed_state (
                pdf_hash VARCHAR(64) NOT NULL,
                unit_key VARCHAR(40) NOT NULL,
                pdf_filename VARCHAR(255) NOT NULL,
                course_title VARCHAR(150),
                course_id INTEGER,
                topic_id INTEGER,
                question_set_id INTEGER,
                question_count INTEGER NOT NULL DEFAULT 0,
                seeded_at TIMESTAMP WITH TIME ZONE NOT NULL,
                PRIMARY KEY (pdf_hash, unit_key)
            );
            """
        )
        cur.execute(
            """
            DO $$
            BEGIN
                EXECUTE 'ALTER TABLE public.syllabus_seed_state ENABLE ROW LEVEL SECURITY';
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    EXECUTE 'REVOKE ALL ON TABLE public.syllabus_seed_state FROM anon';
                END IF;
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    EXECUTE 'REVOKE ALL ON TABLE public.syllabus_seed_state FROM authenticated';
                END IF;
            END $$;
            """
        )
    conn.commit()


def lookup_user_id(conn: Any, email: str, required_role: str | None = None) -> int | None:
    with conn.cursor(row_factory=dict_row) as cur:
        if required_role:
            cur.execute(
                "SELECT id FROM public.users WHERE lower(email) = lower(%s) AND role = %s LIMIT 1",
                (email, required_role),
            )
        else:
            cur.execute(
                "SELECT id FROM public.users WHERE lower(email) = lower(%s) LIMIT 1",
                (email,),
            )
        row = cur.fetchone()
        return int(row["id"]) if row else None


def get_checkpoint_row(conn: Any, pdf_hash: str, unit_key: str) -> dict[str, Any] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT * FROM public.syllabus_seed_state WHERE pdf_hash = %s AND unit_key = %s",
            (pdf_hash, unit_key),
        )
        return cur.fetchone()


def upsert_course_for_syllabus(
    conn: Any,
    *,
    pdf_hash: str,
    pdf_filename: str,
    course_title: str,
    description: str,
    teacher_id: int,
    auto_enroll_student_id: int | None,
) -> int:
    now = utc_now()
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT id FROM public.courses WHERE title = %s AND teacher_id = %s LIMIT 1",
            (course_title, teacher_id),
        )
        existing = cur.fetchone()
        if existing:
            course_id = int(existing["id"])
        else:
            course_id = -1
            for _ in range(10):
                code = generate_class_code()
                cur.execute(
                    """
                    INSERT INTO public.courses (title, description, class_code, teacher_id, created_at)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (class_code) DO NOTHING
                    RETURNING id
                    """,
                    (course_title, description, code, teacher_id, now),
                )
                row = cur.fetchone()
                if row:
                    course_id = int(row["id"])
                    break
            if course_id < 0:
                raise RuntimeError("Could not allocate a unique class_code for course.")

        if auto_enroll_student_id is not None:
            cur.execute(
                """
                INSERT INTO public.enrollments (student_id, course_id, status, enrolled_at, reviewed_at, reviewed_by)
                VALUES (%s, %s, 'approved', %s, %s, %s)
                ON CONFLICT (student_id, course_id) DO NOTHING
                """,
                (auto_enroll_student_id, course_id, now, now, teacher_id),
            )

        cur.execute(
            """
            INSERT INTO public.syllabus_seed_state
                (pdf_hash, unit_key, pdf_filename, course_title, course_id, question_count, seeded_at)
            VALUES (%s, '__meta__', %s, %s, %s, 0, %s)
            ON CONFLICT (pdf_hash, unit_key) DO UPDATE SET
                pdf_filename = EXCLUDED.pdf_filename,
                course_title = EXCLUDED.course_title,
                course_id = EXCLUDED.course_id,
                seeded_at = EXCLUDED.seeded_at
            """,
            (pdf_hash, pdf_filename, course_title, course_id, now),
        )
    conn.commit()
    return course_id


def save_unit_to_db(
    conn: Any,
    *,
    pdf_hash: str,
    pdf_filename: str,
    unit_key: str,
    course_id: int,
    course_title: str,
    teacher_id: int,
    topic_title: str,
    topic_description: str,
    questions: list[dict[str, Any]],
) -> tuple[int, int, int]:
    """Insert Topic, Questions, QuestionOptions, QuestionSet, QuestionSetItems, and checkpoint atomically."""
    now = utc_now()
    inserted_qs = 0

    with conn.cursor(row_factory=dict_row) as cur:
        # 1. Topic (unique on (course_id, title)).
        # Guard against two distinct syllabus units accidentally generating the same title.
        resolved_title = topic_title
        for suffix_num in range(1, 10):
            cur.execute(
                "SELECT id FROM public.topics WHERE course_id = %s AND title = %s LIMIT 1",
                (course_id, resolved_title),
            )
            t_row = cur.fetchone()
            if not t_row:
                cur.execute(
                    """
                    INSERT INTO public.topics (course_id, title, description)
                    VALUES (%s, %s, %s)
                    RETURNING id
                    """,
                    (course_id, resolved_title, topic_description),
                )
                topic_id = int(cur.fetchone()["id"])
                break
            candidate_topic_id = int(t_row["id"])
            cur.execute(
                """
                SELECT unit_key FROM public.syllabus_seed_state
                WHERE pdf_hash = %s AND topic_id = %s AND unit_key <> %s LIMIT 1
                """,
                (pdf_hash, candidate_topic_id, unit_key),
            )
            if cur.fetchone() is None:
                topic_id = candidate_topic_id
                break
            tag = f" (Part {suffix_num + 1})"
            resolved_title = f"{topic_title[: 150 - len(tag)]}{tag}"
        else:
            raise RuntimeError(f"Could not allocate unique topic title for '{topic_title}'.")

        # 2. Published QuestionSet matching this syllabus unit.
        cur.execute(
            "SELECT id FROM public.question_sets WHERE course_id = %s AND title = %s LIMIT 1",
            (course_id, resolved_title),
        )
        qs_row = cur.fetchone()
        if qs_row:
            question_set_id = int(qs_row["id"])
        else:
            cur.execute(
                """
                INSERT INTO public.question_sets
                    (course_id, title, description, is_published, created_by, created_at, updated_at)
                VALUES (%s, %s, %s, TRUE, %s, %s, %s)
                RETURNING id
                """,
                (course_id, resolved_title, topic_description, teacher_id, now, now),
            )
            question_set_id = int(cur.fetchone()["id"])

        # 3. Existing questions for deduplication.
        cur.execute(
            "SELECT id, lower(trim(question_text)) AS norm_text FROM public.questions WHERE topic_id = %s",
            (topic_id,),
        )
        existing_map = {r["norm_text"]: int(r["id"]) for r in cur.fetchall()}

        for idx, q in enumerate(questions):
            norm_text = re.sub(r"\s+", " ", q["question_text"].strip().lower())
            if norm_text in existing_map:
                q_id = existing_map[norm_text]
            else:
                cur.execute(
                    """
                    INSERT INTO public.questions (topic_id, question_text, difficulty, explanation, created_at)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (topic_id, q["question_text"], q["difficulty"], q["explanation"], now),
                )
                q_id = int(cur.fetchone()["id"])
                for opt_idx, opt_text in enumerate(q["options"]):
                    cur.execute(
                        """
                        INSERT INTO public.question_options (question_id, option_text, is_correct)
                        VALUES (%s, %s, %s)
                        """,
                        (q_id, opt_text, opt_idx == q["correct_index"]),
                    )
                existing_map[norm_text] = q_id
                inserted_qs += 1

            cur.execute(
                """
                INSERT INTO public.question_set_items (question_set_id, question_id, marks, order_index)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (question_set_id, question_id) DO NOTHING
                """,
                (question_set_id, q_id, q["marks"], idx),
            )

        # 4. Checkpoint entry.
        cur.execute(
            """
            INSERT INTO public.syllabus_seed_state
                (pdf_hash, unit_key, pdf_filename, course_title, course_id, topic_id, question_set_id, question_count, seeded_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (pdf_hash, unit_key) DO UPDATE SET
                topic_id = EXCLUDED.topic_id,
                question_set_id = EXCLUDED.question_set_id,
                question_count = EXCLUDED.question_count,
                seeded_at = EXCLUDED.seeded_at
            """,
            (
                pdf_hash,
                unit_key,
                pdf_filename,
                course_title,
                course_id,
                topic_id,
                question_set_id,
                len(questions),
                now,
            ),
        )

    conn.commit()
    return topic_id, question_set_id, inserted_qs


def write_local_checkpoint(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


def collect_groq_keys() -> list[tuple[str, str]]:
    keys: list[tuple[str, str]] = []
    for i in range(1, 10):
        val = os.environ.get(f"GROQ_API_KEY_{i}", "").strip()
        if val:
            keys.append((f"KEY_{i}", val))
    if not keys:
        single = os.environ.get("GROQ_API_KEY", "").strip()
        if single:
            keys.append(("KEY_1", single))
    return keys


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Supabase courses & question sets from syllabus PDFs using Groq.")
    parser.add_argument("--syllabus-dir", default="syllabus", help="Directory containing syllabus PDF files.")
    parser.add_argument("--questions-per-unit", type=int, default=9, help="MCQs to generate per unit (default: 9).")
    parser.add_argument("--model", default=os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL), help="Groq model ID.")
    parser.add_argument("--teacher-email", default=os.environ.get("SEED_TEACHER_EMAIL", "teacher@als.test"))
    parser.add_argument("--auto-enroll-student-email", default=os.environ.get("AUTO_ENROLL_STUDENT_EMAIL", ""))
    parser.add_argument("--checkpoint-file", default="state/checkpoint.json")
    parser.add_argument("--dry-run", action="store_true", help="Run Groq generation without writing to the database.")
    parser.add_argument(
        "--offline-dry-run",
        action="store_true",
        help="Only extract and inspect PDFs locally (no Groq calls, no DB writes).",
    )
    args = parser.parse_args()

    syllabus_dir = Path(args.syllabus_dir)
    if not syllabus_dir.exists():
        log(f"ERROR: Syllabus directory not found: {syllabus_dir}")
        return 1

    pdf_files = sorted(syllabus_dir.glob("*.pdf"))
    if not pdf_files:
        log(f"ERROR: No PDF files found in {syllabus_dir}")
        return 1

    questions_per_unit = max(3, min(15, args.questions_per_unit))
    log(f"Found {len(pdf_files)} PDF(s) in '{syllabus_dir}'.")

    syllabi: list[ParsedSyllabus] = []
    for pdf_path in pdf_files:
        parsed = extract_syllabus(pdf_path)
        syllabi.append(parsed)
        log(
            f"  Parsed {pdf_path.name} | hash={parsed.pdf_hash[:10]} "
            f"| hint='{parsed.header_hint[:45]}' | units={len(parsed.units)}"
        )

    if args.offline_dry_run:
        log("Offline dry-run complete — no Groq or database calls made.")
        for s in syllabi:
            print(f"\n--- {s.pdf_path.name} (hint: {s.header_hint}) ---")
            for u in s.units:
                print(f"  [{u.unit_key}] {u.raw_heading} ({len(u.content)} chars)")
        return 0

    api_keys = collect_groq_keys()
    if not api_keys:
        log("ERROR: Set at least GROQ_API_KEY_1 (recommended: GROQ_API_KEY_1, _2, _3).")
        return 1
    log(f"Loaded {len(api_keys)} Groq API key(s) | model={args.model} | workers={len(api_keys)}")

    db_url = os.environ.get("DATABASE_URL", "").strip()
    if not args.dry_run and not db_url:
        log("ERROR: DATABASE_URL is required unless --dry-run is set.")
        return 1
    if not args.dry_run and psycopg is None:
        log("ERROR: psycopg is not installed. Run: pip install -r scripts/requirements-seeder.txt")
        return 1

    checkpoint_path = Path(args.checkpoint_file)
    local_state: dict[str, Any] = {"updated_at": utc_now().isoformat(), "courses": {}, "units_done": []}
    if checkpoint_path.exists():
        try:
            local_state = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    conn = None
    teacher_id = 0
    student_id: int | None = None
    if not args.dry_run:
        conn = psycopg.connect(normalize_pg_url(db_url), connect_timeout=15)
        ensure_checkpoint_table(conn)
        found_teacher = lookup_user_id(conn, args.teacher_email, required_role="teacher")
        if found_teacher is None:
            log(f"ERROR: Teacher account not found for email '{args.teacher_email}'.")
            conn.close()
            return 1
        teacher_id = found_teacher
        if args.auto_enroll_student_email.strip():
            student_id = lookup_user_id(conn, args.auto_enroll_student_email.strip(), required_role="student")
            if student_id is None:
                log(f"WARN: Auto-enroll student '{args.auto_enroll_student_email}' not found; skipping auto-enroll.")
        log(f"Connected to PostgreSQL | teacher_id={teacher_id} | auto_enroll_student_id={student_id}")

    pool = GroqKeyPool(api_keys=api_keys, model=args.model)
    total_inserted_qs = 0
    total_skipped_units = 0
    failures: list[str] = []
    course_info_by_hash: dict[str, dict[str, Any]] = {}
    pending_unit_jobs: list[tuple[ParsedSyllabus, ParsedUnit, int, str]] = []

    try:
        # Phase 1: Course naming & metadata (idempotent against DB checkpoint).
        for idx, s in enumerate(syllabi):
            meta_row = None if args.dry_run else get_checkpoint_row(conn, s.pdf_hash, "__meta__")
            if meta_row and meta_row.get("course_id") and meta_row.get("course_title"):
                course_id = int(meta_row["course_id"])
                course_title = str(meta_row["course_title"])
                log(f"[SKIP META] {s.pdf_path.name} -> '{course_title}' (course_id={course_id})")
            else:
                meta = generate_course_metadata(pool, s, preferred_key_index=idx)
                course_title = meta["course_title"]
                if args.dry_run:
                    course_id = 0
                    log(f"[DRY-RUN META] {s.pdf_path.name} -> '{course_title}' | {meta['description'][:90]}")
                else:
                    course_id = upsert_course_for_syllabus(
                        conn,
                        pdf_hash=s.pdf_hash,
                        pdf_filename=s.pdf_path.name,
                        course_title=course_title,
                        description=meta["description"],
                        teacher_id=teacher_id,
                        auto_enroll_student_id=student_id,
                    )
                    log(f"[COURSE READY] {s.pdf_path.name} -> '{course_title}' (course_id={course_id})")

            course_info_by_hash[s.pdf_hash] = {"course_id": course_id, "course_title": course_title}
            local_state.setdefault("courses", {})[s.pdf_hash] = {
                "filename": s.pdf_path.name,
                "course_id": course_id,
                "course_title": course_title,
            }
            write_local_checkpoint(checkpoint_path, local_state)

            for u in s.units:
                if not args.dry_run:
                    existing_unit = get_checkpoint_row(conn, s.pdf_hash, u.unit_key)
                    if existing_unit and int(existing_unit.get("question_count") or 0) > 0:
                        total_skipped_units += 1
                        log(f"  [SKIP UNIT] '{course_title}' / {u.unit_key} already seeded ({existing_unit['question_count']} Qs)")
                        continue
                pending_unit_jobs.append((s, u, course_id, course_title))

        log(
            f"Phase 2: Generating {len(pending_unit_jobs)} unit(s) across {len(api_keys)} worker(s) "
            f"({total_skipped_units} skipped from checkpoint)..."
        )

        # Phase 2: Generate MCQs concurrently (3 workers bound across 3 keys),
        # and write each completed unit to PostgreSQL on the main thread!
        def run_unit(job_idx: int, job: tuple[ParsedSyllabus, ParsedUnit, int, str]) -> dict[str, Any]:
            s, u, course_id, course_title = job
            content = generate_unit_content(
                pool,
                course_title=course_title,
                unit=u,
                questions_per_unit=questions_per_unit,
                preferred_key_index=job_idx % len(api_keys),
            )
            return {
                "syllabus": s,
                "unit": u,
                "course_id": course_id,
                "course_title": course_title,
                "content": content,
            }

        with ThreadPoolExecutor(max_workers=len(api_keys)) as executor:
            futures = {
                executor.submit(run_unit, i, job): job
                for i, job in enumerate(pending_unit_jobs)
            }
            for fut in as_completed(futures):
                s, u, _cid, course_title = futures[fut]
                try:
                    result = fut.result()
                except QuotaExhaustedError as exc:
                    msg = f"{course_title} / {u.unit_key}: {exc}"
                    failures.append(msg)
                    log(f"[QUOTA STOP] {msg}")
                    for pending in futures:
                        pending.cancel()
                    break
                except Exception as exc:
                    msg = f"{course_title} / {u.unit_key}: {exc}"
                    failures.append(msg)
                    log(f"[UNIT FAILED] {msg}")
                    continue

                content = result["content"]
                if args.dry_run:
                    log(
                        f"  [DRY-RUN UNIT] '{course_title}' / {u.unit_key} -> "
                        f"'{content['topic_title']}' ({len(content['questions'])} valid Qs)"
                    )
                    total_inserted_qs += len(content["questions"])
                else:
                    topic_id, qset_id, inserted = save_unit_to_db(
                        conn,
                        pdf_hash=s.pdf_hash,
                        pdf_filename=s.pdf_path.name,
                        unit_key=u.unit_key,
                        course_id=result["course_id"],
                        course_title=course_title,
                        teacher_id=teacher_id,
                        topic_title=content["topic_title"],
                        topic_description=content["topic_description"],
                        questions=content["questions"],
                    )
                    total_inserted_qs += inserted
                    log(
                        f"  [SEEDED] '{course_title}' / {u.unit_key} -> '{content['topic_title']}' "
                        f"(topic={topic_id}, set={qset_id}, +{inserted} Qs)"
                    )

                local_state.setdefault("units_done", []).append(
                    {
                        "pdf_hash": s.pdf_hash,
                        "unit_key": u.unit_key,
                        "course_title": course_title,
                        "topic_title": content["topic_title"],
                        "questions": len(content["questions"]),
                    }
                )
                local_state["updated_at"] = utc_now().isoformat()
                write_local_checkpoint(checkpoint_path, local_state)

    except QuotaExhaustedError as exc:
        failures.append(str(exc))
        log(f"[QUOTA STOP] {exc}")
    finally:
        pool.close()
        if conn is not None:
            conn.close()

    log("=== SEED SUMMARY ===")
    log(f"Key pool stats : {pool.summary()}")
    log(f"Courses parsed : {len(syllabi)}")
    log(f"Units skipped  : {total_skipped_units}")
    log(f"Questions added: {total_inserted_qs}")
    log(f"Failures       : {len(failures)}")
    for f in failures:
        log(f"  - {f}")

    # Write concise GitHub Actions job summary when running in CI.
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as fh:
            fh.write("## Syllabus Seeding Summary\n")
            fh.write(f"- **Model:** `{args.model}`\n")
            fh.write(f"- **Courses processed:** {len(syllabi)}\n")
            fh.write(f"- **Units skipped (checkpoint):** {total_skipped_units}\n")
            fh.write(f"- **Questions {'validated (dry-run)' if args.dry_run else 'inserted'}:** {total_inserted_qs}\n")
            fh.write(f"- **Key pool:** {pool.summary()}\n")
            fh.write(f"- **Failures:** {len(failures)}\n")

    return 2 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
