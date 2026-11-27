"""Tasks & Schedule: tugas, jadwal, timer belajar, target, dan briefing."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.core.timeutil import now_iso, now_wib
from app.database import database, repo
from app.system import settings_service

PRIORITIES = ("rendah", "normal", "tinggi")
STATUSES = ("terbuka", "selesai")


class TaskError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def list_tasks(status: str = "", include_past: bool = True) -> list[dict]:
    sql = "SELECT * FROM tasks"
    params: list[Any] = []
    if status in STATUSES:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY CASE WHEN due_at IS NULL THEN 1 ELSE 0 END, due_at, created_at"
    rows = repo.rows(sql, tuple(params))
    if not include_past:
        today = now_wib().date().isoformat()
        rows = [row for row in rows if not row["due_at"] or row["due_at"][:10] >= today]
    return rows


def create_task(
    title: str, due_at: str = "", priority: str = "normal", notes: str = ""
) -> dict:
    title = title.strip()
    if not title:
        raise TaskError("Judul tugas wajib diisi.")
    if priority not in PRIORITIES:
        priority = "normal"
    if due_at:
        try:
            datetime.fromisoformat(due_at)
        except ValueError as error:
            raise TaskError("Format tanggal/waktu tidak valid (gunakan ISO-8601).") from error
    task_id = database.new_id()
    stamp = now_iso()
    repo.insert(
        "INSERT INTO tasks(id, user_id, title, due_at, status, priority, created_at,"
        " updated_at) VALUES(?,?,?,?,?,?,?,?)",
        (task_id, "owner", title[:200], due_at or None, "terbuka", priority, stamp, stamp),
    )
    return repo.one("SELECT * FROM tasks WHERE id = ?", (task_id,))  # type: ignore[return-value]


def update_task(task_id: str, values: dict) -> dict:
    task = repo.one("SELECT * FROM tasks WHERE id = ?", (task_id,))
    if not task:
        raise TaskError("Tugas tidak ditemukan.", 404)
    title = str(values.get("title", task["title"])).strip()[:200]
    if not title:
        raise TaskError("Judul tugas tidak boleh kosong.")
    status = values.get("status", task["status"])
    if status not in STATUSES:
        status = task["status"]
    priority = values.get("priority", task["priority"])
    if priority not in PRIORITIES:
        priority = task["priority"]
    due_at = values.get("due_at", task["due_at"])
    if due_at:
        try:
            datetime.fromisoformat(str(due_at))
        except ValueError as error:
            raise TaskError("Format tanggal tidak valid.") from error
    repo.update(
        "UPDATE tasks SET title = ?, due_at = ?, status = ?, priority = ?,"
        " updated_at = ? WHERE id = ?",
        (title, due_at or None, status, priority, now_iso(), task_id),
    )
    return repo.one("SELECT * FROM tasks WHERE id = ?", (task_id,))  # type: ignore[return-value]


def delete_task(task_id: str) -> None:
    if repo.delete("DELETE FROM tasks WHERE id = ?", (task_id,)) == 0:
        raise TaskError("Tugas tidak ditemukan.", 404)


def _to_wib_iso(value: str) -> str:
    """Normalisasi timestamp klien ke ISO WIB agar pengelompokan harian benar."""

    if not value:
        return now_iso()
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return now_iso()
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=now_wib().tzinfo)
    return parsed.astimezone(now_wib().tzinfo).isoformat(timespec="seconds")


def add_study_session(topic: str, seconds: int, started_at: str = "") -> dict:
    topic = (topic or "Belajar").strip()[:120]
    seconds = max(1, min(int(seconds or 0), 12 * 3600))
    session_id = database.new_id()
    started = _to_wib_iso(started_at)
    repo.insert(
        "INSERT INTO study_sessions(id, user_id, topic, seconds, started_at,"
        " ended_at, created_at) VALUES(?,?,?,?,?,?,?)",
        (session_id, "owner", topic, seconds, started, now_iso(), now_iso()),
    )
    return repo.one("SELECT * FROM study_sessions WHERE id = ?", (session_id,))  # type: ignore[return-value]


def _today_minutes() -> int:
    today = now_wib().date().isoformat()
    seconds = repo.scalar(
        "SELECT COALESCE(SUM(seconds), 0) FROM study_sessions WHERE substr(started_at,1,10) = ?",
        (today,),
    ) or 0
    return round(seconds / 60)


def _week_minutes() -> int:
    start = (now_wib().date() - timedelta(days=6)).isoformat()
    seconds = repo.scalar(
        "SELECT COALESCE(SUM(seconds), 0) FROM study_sessions WHERE substr(started_at,1,10) >= ?",
        (start,),
    ) or 0
    return round(seconds / 60)


def briefing() -> dict:
    today = now_wib().date().isoformat()
    tasks = list_tasks(status="terbuka")
    todays = [task for task in tasks if task["due_at"] and task["due_at"][:10] == today]
    overdue = [
        task
        for task in tasks
        if task["due_at"] and task["due_at"][:10] < today
    ]
    upcoming = sorted(
        [task for task in tasks if task["due_at"] and task["due_at"][:10] > today],
        key=lambda task: task["due_at"],
    )[:5]
    daily_goal = int(settings_service.get("daily_goal_minutes", 60))
    week_goal = int(settings_service.get("weekly_goal_minutes", 300))
    minutes_today = _today_minutes()
    minutes_week = _week_minutes()

    lines = [f"Hari ini {now_wib().strftime('%d %B %Y')}."]
    if todays:
        lines.append(f"{len(todays)} tugas jatuh tempo hari ini.")
    if overdue:
        lines.append(f"{len(overdue)} tugas sudah lewat tenggat.")
    if not todays and not overdue:
        lines.append("Tidak ada tenggat mendesak.")
    lines.append(
        f"Belajar hari ini {minutes_today} menit dari target {daily_goal} menit."
    )
    lines.append(f"Minggu ini {minutes_week} menit dari target {week_goal} menit.")

    return {
        "text": " ".join(lines),
        "date": today,
        "today_tasks": todays,
        "overdue_tasks": overdue,
        "upcoming": upcoming,
        "minutes_today": minutes_today,
        "minutes_week": minutes_week,
        "daily_goal_minutes": daily_goal,
        "weekly_goal_minutes": week_goal,
    }
