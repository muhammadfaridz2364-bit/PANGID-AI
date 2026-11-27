"""Learning Center: kursus, progres, flashcard, kuis, dan analitik belajar."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from app.ai import provider
from app.ai.errors import AIError
from app.core.textutil import extract_json_array
from app.core.timeutil import now_iso, now_wib
from app.database import database, repo

MASTERY_LEVELS = [
    "belum_mulai",
    "sedang_belajar",
    "mulai_memahami",
    "memahami",
    "menguasai",
]

MASTERY_LABELS = {
    "belum_mulai": "Belum mulai",
    "sedang_belajar": "Sedang belajar",
    "mulai_memahami": "Mulai memahami",
    "memahami": "Memahami",
    "menguasai": "Menguasai",
}


class LearningError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def overview() -> dict[str, Any]:
    courses = repo.rows("SELECT * FROM courses ORDER BY updated_at DESC")
    records = repo.rows(
        "SELECT * FROM learning_records ORDER BY updated_at DESC LIMIT 100"
    )
    for record in records:
        record["mastery_label"] = MASTERY_LABELS.get(
            record["mastery_level"], record["mastery_level"]
        )
    flashcards = repo.scalar("SELECT COUNT(*) FROM flashcards") or 0
    attempts = repo.rows(
        "SELECT * FROM quiz_attempts ORDER BY created_at DESC LIMIT 10"
    )
    minutes = repo.scalar(
        "SELECT COALESCE(SUM(seconds), 0) FROM study_sessions"
    ) or 0
    return {
        "courses": courses,
        "records": records,
        "flashcards": flashcards,
        "attempts": attempts,
        "mastery_levels": MASTERY_LEVELS,
        "mastery_labels": MASTERY_LABELS,
        "study_minutes": round(minutes / 60, 1),
    }


def create_course(title: str, subject: str = "Informatika", description: str = "") -> dict:
    title = title.strip()
    if not title:
        raise LearningError("Judul kursus wajib diisi.")
    course_id = database.new_id()
    stamp = now_iso()
    repo.insert(
        "INSERT INTO courses(id, title, subject, description, created_at, updated_at)"
        " VALUES(?,?,?,?,?,?)",
        (course_id, title[:120], subject.strip()[:80] or "Informatika", description.strip()[:1000], stamp, stamp),
    )
    repo.audit("owner", "learning.course.create", course_id, title[:120])
    return repo.one("SELECT * FROM courses WHERE id = ?", (course_id,))  # type: ignore[return-value]


def delete_course(course_id: str) -> None:
    if repo.one("SELECT id FROM courses WHERE id = ?", (course_id,)) is None:
        raise LearningError("Kursus tidak ditemukan.", 404)
    repo.delete("DELETE FROM courses WHERE id = ?", (course_id,))
    repo.audit("owner", "learning.course.delete", course_id, None)


def record_progress(
    topic: str,
    mastery_level: str = "sedang_belajar",
    score: float | None = None,
    duration_seconds: int = 0,
    notes: str = "",
    course_id: str | None = None,
) -> dict:
    topic = topic.strip()
    if not topic:
        raise LearningError("Topik wajib diisi.")
    if mastery_level not in MASTERY_LEVELS:
        raise LearningError("Tingkat penguasaan tidak valid.")
    duration_seconds = max(0, min(int(duration_seconds or 0), 86400))
    record_id = database.new_id()
    stamp = now_iso()
    repo.insert(
        "INSERT INTO learning_records(id, user_id, course_id, topic, mastery_level,"
        " score, duration_seconds, notes, created_at, updated_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            record_id,
            "owner",
            course_id,
            topic[:200],
            mastery_level,
            score,
            duration_seconds,
            notes.strip()[:1000],
            stamp,
            stamp,
        ),
    )
    return repo.one("SELECT * FROM learning_records WHERE id = ?", (record_id,))  # type: ignore[return-value]


def list_flashcards(course_id: str | None = None) -> list[dict]:
    if course_id:
        return repo.rows(
            "SELECT * FROM flashcards WHERE course_id = ? ORDER BY created_at DESC",
            (course_id,),
        )
    return repo.rows("SELECT * FROM flashcards ORDER BY created_at DESC LIMIT 200")


def create_flashcard(front: str, back: str, course_id: str | None = None) -> dict:
    front, back = front.strip(), back.strip()
    if not front or not back:
        raise LearningError("Pertanyaan dan jawaban flashcard wajib diisi.")
    card_id = database.new_id()
    repo.insert(
        "INSERT INTO flashcards(id, course_id, front, back, created_at)"
        " VALUES(?,?,?,?,?)",
        (card_id, course_id, front[:500], back[:2000], now_iso()),
    )
    return repo.one("SELECT * FROM flashcards WHERE id = ?", (card_id,))  # type: ignore[return-value]


def delete_flashcard(card_id: str) -> None:
    if repo.delete("DELETE FROM flashcards WHERE id = ?", (card_id,)) == 0:
        raise LearningError("Flashcard tidak ditemukan.", 404)


def generate_flashcards(topic: str, count: int = 5, course_id: str | None = None) -> list[dict]:
    topic = topic.strip()
    if not topic:
        raise LearningError("Topik wajib diisi.")
    count = max(1, min(int(count or 5), 12))
    messages = [
        {
            "role": "system",
            "content": (
                "Buat flashcard belajar Informatika dalam Bahasa Indonesia. "
                f"Balas HANYA JSON array berisi objek {{\"front\": string, \"back\": string}} "
                f"sebanyak {count}. Jangan menambah teks lain."
            ),
        },
        {"role": "user", "content": f"Topik: {topic}"},
    ]
    try:
        raw = provider.chat(messages)
        items = extract_json_array(raw)
    except AIError as error:
        raise LearningError(str(error), error.status) from error
    except ValueError as error:
        raise LearningError(
            "AI tidak mengembalikan format flashcard yang valid. Coba lagi.", 502
        ) from error

    created = []
    for item in items[:count]:
        if not isinstance(item, dict):
            continue
        front = str(item.get("front", "")).strip()
        back = str(item.get("back", "")).strip()
        if front and back:
            created.append(create_flashcard(front, back, course_id))
    if not created:
        raise LearningError("AI tidak menghasilkan flashcard yang bisa dipakai.", 502)
    return created


def _parse_quiz(raw: str) -> list[dict]:
    items = extract_json_array(raw)
    questions = []
    for item in items:
        if not isinstance(item, dict):
            continue
        question = str(item.get("q") or item.get("question") or "").strip()
        options = item.get("options")
        answer = item.get("answer")
        explanation = str(item.get("explanation", "")).strip()
        if not question or not isinstance(options, list) or len(options) < 2:
            continue
        options = [str(option).strip() for option in options if str(option).strip()]
        if len(options) < 2:
            continue
        try:
            answer_index = int(answer) if answer is not None else -1
        except (TypeError, ValueError):
            answer_index = -1
        if not 0 <= answer_index < len(options):
            answer_index = -1
        questions.append(
            {
                "q": question,
                "options": options,
                "answer": answer_index,
                "explanation": explanation,
            }
        )
    if not questions:
        raise ValueError("Tidak ada pertanyaan valid.")
    return questions


def generate_quiz(topic: str, count: int = 5) -> list[dict]:
    topic = topic.strip()
    if not topic:
        raise LearningError("Topik kuis wajib diisi.")
    count = max(1, min(int(count or 5), 10))
    messages = [
        {
            "role": "system",
            "content": (
                "Buat kuis pilihan ganda Informatika berbahasa Indonesia. Balas HANYA "
                "JSON array berisi objek {\"q\": string, \"options\": [string], "
                "\"answer\": indeks_jawaban_benar, \"explanation\": string}. "
                f"Buat {count} soal, 4 opsi tiap soal, tanpa markdown."
            ),
        },
        {"role": "user", "content": f"Topik: {topic}"},
    ]
    try:
        raw = provider.chat(messages)
        questions = _parse_quiz(raw)
    except AIError as error:
        raise LearningError(str(error), error.status) from error
    except ValueError as error:
        raise LearningError(
            "AI tidak mengembalikan kuis yang valid (model kecil kadang gagal format). "
            "Coba lagi atau topik yang lebih spesifik.",
            502,
        ) from error
    return questions[:count]


def submit_quiz(topic: str, total: int, correct: int) -> dict:
    total = max(1, int(total))
    correct = max(0, min(int(correct), total))
    score = round(correct / total * 100, 1)
    attempt_id = database.new_id()
    repo.insert(
        "INSERT INTO quiz_attempts(id, topic, total, correct, score, created_at)"
        " VALUES(?,?,?,?,?,?)",
        (attempt_id, topic.strip()[:120] or "Kuis", total, correct, score, now_iso()),
    )
    mastery = (
        "menguasai"
        if score >= 90
        else "memahami"
        if score >= 75
        else "mulai_memahami"
        if score >= 55
        else "sedang_belajar"
    )
    record_progress(
        topic=topic or "Kuis",
        mastery_level=mastery,
        score=score,
        notes=f"Kuis {correct}/{total}",
    )
    return {"score": score, "mastery": mastery, "attempt_id": attempt_id}


def analytics() -> dict:
    """Data 7 hari terakhir dari study_sessions dan quiz_attempts."""

    today = now_wib().date()
    days = [(today - timedelta(days=offset)) for offset in range(6, -1, -1)]
    minutes_map = {day.isoformat(): 0 for day in days}
    score_map = {day.isoformat(): [] for day in days}
    start = (today - timedelta(days=6)).isoformat()

    for row in repo.rows(
        "SELECT seconds, started_at FROM study_sessions WHERE started_at >= ?",
        (start,),
    ):
        key = row["started_at"][:10]
        if key in minutes_map:
            minutes_map[key] += round((row["seconds"] or 0) / 60)
    for row in repo.rows(
        "SELECT score, created_at FROM quiz_attempts WHERE created_at >= ?", (start,)
    ):
        key = row["created_at"][:10]
        if key in score_map:
            score_map[key].append(row["score"])

    series = []
    for day in days:
        key = day.isoformat()
        scores = score_map[key]
        series.append(
            {
                "date": key,
                "label": day.strftime("%d/%m"),
                "minutes": minutes_map[key],
                "avg_score": round(sum(scores) / len(scores), 1) if scores else None,
            }
        )

    total_seconds = repo.scalar("SELECT COALESCE(SUM(seconds), 0) FROM study_sessions") or 0
    streak = 0
    active_days = {
        row["started_at"][:10]
        for row in repo.rows("SELECT started_at FROM study_sessions")
    }
    cursor = today
    while cursor.isoformat() in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return {
        "series": series,
        "total_minutes": round(total_seconds / 60, 1),
        "streak_days": streak,
    }
