"""Helper query database dan audit log untuk PANGID AI."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from app.core.timeutil import now_iso
from app.database import database


def rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with database.connection() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def one(sql: str, params: tuple = ()) -> dict[str, Any] | None:
    result = rows(sql, params)
    return result[0] if result else None


def scalar(sql: str, params: tuple = ()) -> Any:
    with database.connection() as conn:
        row = conn.execute(sql, params).fetchone()
    return row[0] if row else None


def insert(sql: str, params: tuple = ()) -> None:
    with database.transaction() as conn:
        conn.execute(sql, params)


def update(sql: str, params: tuple = ()) -> int:
    with database.transaction() as conn:
        cursor = conn.execute(sql, params)
        return cursor.rowcount


def delete(sql: str, params: tuple = ()) -> int:
    return update(sql, params)


def setting_get(key: str, default: Any = None) -> Any:
    row = one("SELECT value FROM settings WHERE key = ?", (key,))
    if row is None:
        return default
    value = row["value"]
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return value


def setting_set(key: str, value: Any) -> None:
    raw = json.dumps(value, ensure_ascii=False)
    stamp = now_iso()
    with database.transaction() as conn:
        conn.execute(
            "INSERT INTO settings(key, value, updated_at) VALUES(?,?,?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value,"
            " updated_at = excluded.updated_at",
            (key, raw, stamp),
        )


def setting_delete(key: str) -> None:
    delete("DELETE FROM settings WHERE key = ?", (key,))


def ensure_owner() -> str:
    """Pastikan baris pengguna utama ada; kembalikan id-nya."""

    owner_id = "owner"
    if one("SELECT id FROM users WHERE id = ?", (owner_id,)) is None:
        stamp = now_iso()
        with database.transaction() as conn:
            conn.execute(
                "INSERT INTO users(id, name, role, created_at, updated_at)"
                " VALUES(?,?,?,?,?)",
                (owner_id, "Pemilik", "owner", stamp, stamp),
            )
    return owner_id


def audit(actor: str, action: str, target: str | None = None, detail: str | None = None) -> None:
    try:
        insert(
            "INSERT INTO audit_logs(id, actor, action, target, detail, created_at)"
            " VALUES(?,?,?,?,?,?)",
            (database.new_id(), actor, action, target, detail, now_iso()),
        )
    except sqlite3.Error:
        # Audit tidak boleh menggagalkan operasi utama.
        pass
