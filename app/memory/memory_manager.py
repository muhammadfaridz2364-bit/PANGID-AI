"""Smart Memory: empat lapisan memori dengan persetujuan pengguna."""

from __future__ import annotations

import re
from typing import Any

from app.core.timeutil import now_iso
from app.database import database, repo

LAYERS = ("working", "personal", "knowledge", "progress")
PAUSE_KEY = "memory.paused"

SENSITIVE_PATTERNS = [
    re.compile(r"\b(password|passwd|kata\s*sandi)\b", re.IGNORECASE),
    re.compile(r"\b(api[\s_-]?key|token|secret)\b", re.IGNORECASE),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}"),
    re.compile(r"\b\d{16}\b"),
]


class MemoryError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def is_paused() -> bool:
    return bool(repo.setting_get(PAUSE_KEY, 0))


def set_paused(paused: bool) -> None:
    repo.setting_set(PAUSE_KEY, 1 if paused else 0)
    repo.audit("owner", "memory.pause" if paused else "memory.resume", "memory", None)


def looks_sensitive(text: str) -> bool:
    return any(pattern.search(text) for pattern in SENSITIVE_PATTERNS)


def list_memories(query: str = "", layer: str = "") -> list[dict[str, Any]]:
    sql = "SELECT * FROM memories WHERE approved = 1"
    params: list[Any] = []
    if layer in LAYERS:
        sql += " AND layer = ?"
        params.append(layer)
    if query.strip():
        sql += " AND content LIKE ?"
        params.append(f"%{query.strip()}%")
    sql += " ORDER BY updated_at DESC"
    return repo.rows(sql, tuple(params))


def create_memory(content: str, layer: str = "personal", source: str = "manual") -> dict[str, Any]:
    content = content.strip()
    if not content:
        raise MemoryError("Isi memori tidak boleh kosong.")
    if len(content) > 2000:
        raise MemoryError("Memori terlalu panjang (maksimal 2000 karakter).")
    if layer not in LAYERS:
        raise MemoryError("Lapisan memori tidak valid.")
    if looks_sensitive(content):
        raise MemoryError(
            "Konten tampak berisi password/API key. Memori sensitif tidak disimpan otomatis.",
            422,
        )
    if is_paused():
        raise MemoryError("Memori sedang dijeda. Aktifkan kembali di halaman Memory.", 409)

    existing = repo.one(
        "SELECT id FROM memories WHERE lower(content) = lower(?)", (content,)
    )
    if existing:
        return repo.one("SELECT * FROM memories WHERE id = ?", (existing["id"],))  # type: ignore[return-value]

    memory_id = database.new_id()
    stamp = now_iso()
    repo.insert(
        "INSERT INTO memories(id, user_id, layer, content, source, approved,"
        " created_at, updated_at) VALUES(?,?,?,?,?,?,?,?)",
        (memory_id, "owner", layer, content, source[:120], 1, stamp, stamp),
    )
    repo.audit("owner", "memory.create", memory_id, f"Lapisan {layer}")
    return repo.one("SELECT * FROM memories WHERE id = ?", (memory_id,))  # type: ignore[return-value]


def update_memory(memory_id: str, content: str, layer: str | None = None) -> dict[str, Any]:
    memory = repo.one("SELECT * FROM memories WHERE id = ?", (memory_id,))
    if not memory:
        raise MemoryError("Memori tidak ditemukan.", 404)
    content = content.strip()
    if not content:
        raise MemoryError("Isi memori tidak boleh kosong.")
    if looks_sensitive(content):
        raise MemoryError("Konten sensitif tidak boleh disimpan.", 422)
    new_layer = layer if layer in LAYERS else memory["layer"]
    repo.update(
        "UPDATE memories SET content = ?, layer = ?, updated_at = ? WHERE id = ?",
        (content, new_layer, now_iso(), memory_id),
    )
    repo.audit("owner", "memory.update", memory_id, None)
    return repo.one("SELECT * FROM memories WHERE id = ?", (memory_id,))  # type: ignore[return-value]


def delete_memory(memory_id: str) -> None:
    if repo.one("SELECT id FROM memories WHERE id = ?", (memory_id,)) is None:
        raise MemoryError("Memori tidak ditemukan.", 404)
    repo.delete("DELETE FROM memories WHERE id = ?", (memory_id,))
    repo.audit("owner", "memory.delete", memory_id, "Memori dihapus permanen.")


def snippets_for_chat() -> list[str]:
    if is_paused():
        return []
    rows = repo.rows(
        "SELECT content FROM memories WHERE approved = 1 AND layer IN"
        " ('personal','knowledge','progress') ORDER BY updated_at DESC LIMIT 8"
    )
    return [row["content"] for row in rows]
