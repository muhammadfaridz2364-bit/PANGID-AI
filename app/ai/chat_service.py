"""Percakapan AI: riwayat, streaming, stop, regenerate, edit, feedback."""

from __future__ import annotations

import logging
import threading
from typing import Any, Iterator

from app.ai import provider, response_engine
from app.ai.errors import AIError, AICancelled
from app.core import config
from app.core.timeutil import now_iso
from app.database import database, repo
from app.documents import document_service
from app.memory import memory_manager
from app.system import metrics

log = logging.getLogger("pangid.chat")

MODES = ("chat", "mentor", "learn", "code", "ml", "document")


class ChatError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def list_conversations(query: str = "") -> list[dict]:
    if query.strip():
        pattern = f"%{query.strip()}%"
        return repo.rows(
            "SELECT * FROM conversations WHERE title LIKE ? OR id IN ("
            " SELECT conversation_id FROM messages WHERE content LIKE ?)"
            " ORDER BY updated_at DESC LIMIT 100",
            (pattern, pattern),
        )
    return repo.rows("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT 100")


def create_conversation(mode: str = "chat", title: str = "Percakapan baru") -> dict:
    if mode not in MODES:
        mode = "chat"
    conversation_id = database.new_id()
    stamp = now_iso()
    repo.insert(
        "INSERT INTO conversations(id, user_id, mode, title, created_at, updated_at)"
        " VALUES(?,?,?,?,?,?)",
        (conversation_id, "owner", mode, title.strip()[:120] or "Percakapan baru", stamp, stamp),
    )
    return repo.one("SELECT * FROM conversations WHERE id = ?", (conversation_id,))  # type: ignore[return-value]


def get_conversation(conversation_id: str) -> dict | None:
    return repo.one("SELECT * FROM conversations WHERE id = ?", (conversation_id,))


def rename_conversation(conversation_id: str, title: str) -> dict:
    title = title.strip()
    if not title:
        raise ChatError("Judul tidak boleh kosong.")
    if repo.update(
        "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
        (title[:120], now_iso(), conversation_id),
    ) == 0:
        raise ChatError("Percakapan tidak ditemukan.", 404)
    return get_conversation(conversation_id)  # type: ignore[return-value]


def delete_conversation(conversation_id: str) -> None:
    if repo.delete("DELETE FROM conversations WHERE id = ?", (conversation_id,)) == 0:
        raise ChatError("Percakapan tidak ditemukan.", 404)


def messages(conversation_id: str) -> list[dict]:
    rows = repo.rows(
        "SELECT m.*, f.value AS feedback FROM messages m"
        " LEFT JOIN message_feedback f ON f.message_id = m.id"
        " WHERE m.conversation_id = ? ORDER BY m.created_at, m.rowid",
        (conversation_id,),
    )
    return rows


def _history(conversation_id: str) -> list[dict]:
    rows = repo.rows(
        "SELECT role, content FROM messages WHERE conversation_id = ?"
        " ORDER BY rowid DESC LIMIT 12",
        (conversation_id,),
    )
    return list(reversed(rows))


def _document_text(document_id: str | None) -> str | None:
    if not document_id:
        return None
    try:
        document = document_service.get_document(document_id)
    except document_service.DocumentError:
        raise ChatError("Dokumen lampiran tidak ditemukan.", 404)
    return (document.get("content") or "")[:6000] or "Dokumen tidak memiliki teks yang terbaca."


def _add_message(conversation_id: str, role: str, content: str) -> dict:
    message_id = database.new_id()
    stamp = now_iso()
    repo.insert(
        "INSERT INTO messages(id, conversation_id, role, content, created_at)"
        " VALUES(?,?,?,?,?)",
        (message_id, conversation_id, role, content, stamp),
    )
    repo.update(
        "UPDATE conversations SET updated_at = ? WHERE id = ?",
        (stamp, conversation_id),
    )
    return {
        "id": message_id,
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "created_at": stamp,
    }


def _build(mode: str, conversation_id: str, user_message: str | None, document_id: str | None) -> list[dict]:
    history = _history(conversation_id)
    if user_message:
        history = [item for item in history if item["role"] in ("user", "assistant")]
    return response_engine.build_messages(
        mode=mode,
        history=history,
        user_message=user_message or "",
        memory=memory_manager.snippets_for_chat(),
        document=_document_text(document_id),
    )


def _ndjson(event: dict) -> bytes:
    import json

    return (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")


def stream_chat(
    request_id: str,
    message: str,
    mode: str = "chat",
    conversation_id: str | None = None,
    document_id: str | None = None,
) -> Iterator[bytes]:
    message = (message or "").strip()
    if not message:
        raise ChatError("Pesan tidak boleh kosong.")
    if len(message) > config.MAX_CHAT_MESSAGE:
        raise ChatError("Pesan terlalu panjang (maksimal 8000 karakter).", 413)
    if mode not in MODES:
        mode = "chat"

    conversation = get_conversation(conversation_id) if conversation_id else None
    if conversation_id and not conversation:
        raise ChatError("Percakapan tidak ditemukan.", 404)
    if not conversation:
        conversation = create_conversation(mode, message[:60])
    conversation_id = conversation["id"]

    history_messages = _history(conversation_id)
    user_record = _add_message(conversation_id, "user", message)
    prompt = response_engine.build_messages(
        mode=mode,
        history=history_messages,
        user_message=message,
        memory=memory_manager.snippets_for_chat(),
        document=_document_text(document_id),
    )

    cancel = metrics.register_active(request_id)

    def generator() -> Iterator[bytes]:
        parts: list[str] = []
        saved = False
        try:
            yield _ndjson(
                {
                    "type": "meta",
                    "conversation_id": conversation_id,
                    "user_message": user_record,
                    "request_id": request_id,
                    "mode": mode,
                }
            )
            try:
                for delta in provider.chat_stream(prompt, cancel=cancel):
                    parts.append(delta)
                    yield _ndjson({"type": "delta", "text": delta})
            except AICancelled:
                pass
            except AIError as error:
                yield _ndjson(
                    {"type": "error", "message": str(error), "code": error.code}
                )
                return

            text = "".join(parts).strip()
            if not text:
                yield _ndjson(
                    {
                        "type": "error",
                        "message": "Model tidak mengembalikan jawaban. Coba lagi.",
                        "code": "empty",
                    }
                )
                return
            assistant = _add_message(conversation_id, "assistant", text)
            saved = True
            yield _ndjson(
                {
                    "type": "done",
                    "message": assistant,
                    "stopped": cancel.is_set(),
                }
            )
        except GeneratorExit:
            if not saved:
                text = "".join(parts).strip()
                if text:
                    _add_message(conversation_id, "assistant", text + "\n\n_(dihentikan)_")
            raise
        finally:
            metrics.finish_active(request_id)

    return generator()


def stream_regenerate(
    request_id: str,
    conversation_id: str,
    mode: str = "chat",
    document_id: str | None = None,
) -> Iterator[bytes]:
    conversation = get_conversation(conversation_id)
    if not conversation:
        raise ChatError("Percakapan tidak ditemukan.", 404)
    all_messages = messages(conversation_id)
    last_assistant = next(
        (item for item in reversed(all_messages) if item["role"] == "assistant"), None
    )
    if last_assistant:
        repo.delete("DELETE FROM message_feedback WHERE message_id = ?", (last_assistant["id"],))
        repo.delete("DELETE FROM messages WHERE id = ?", (last_assistant["id"],))
    prompt = _build(mode, conversation_id, None, document_id)
    cancel = metrics.register_active(request_id)

    def generator() -> Iterator[bytes]:
        parts: list[str] = []
        try:
            yield _ndjson(
                {"type": "meta", "conversation_id": conversation_id, "request_id": request_id}
            )
            try:
                for delta in provider.chat_stream(prompt, cancel=cancel):
                    parts.append(delta)
                    yield _ndjson({"type": "delta", "text": delta})
            except AICancelled:
                pass
            except AIError as error:
                yield _ndjson({"type": "error", "message": str(error), "code": error.code})
                return
            text = "".join(parts).strip()
            if not text:
                yield _ndjson({"type": "error", "message": "Model tidak mengembalikan jawaban.", "code": "empty"})
                return
            assistant = _add_message(conversation_id, "assistant", text)
            yield _ndjson({"type": "done", "message": assistant, "stopped": cancel.is_set()})
        finally:
            metrics.finish_active(request_id)

    return generator()


def edit_message(message_id: str, content: str) -> dict:
    content = content.strip()
    if not content:
        raise ChatError("Isi pesan tidak boleh kosong.")
    message = repo.one("SELECT * FROM messages WHERE id = ?", (message_id,))
    if not message:
        raise ChatError("Pesan tidak ditemukan.", 404)
    if message["role"] != "user":
        raise ChatError("Hanya pesan pengguna yang dapat diedit.")
    repo.update("UPDATE messages SET content = ? WHERE id = ?", (content, message_id))
    repo.delete(
        "DELETE FROM messages WHERE conversation_id = ? AND rowid >"
        " (SELECT rowid FROM messages WHERE id = ?)",
        (message["conversation_id"], message_id),
    )
    return repo.one("SELECT * FROM messages WHERE id = ?", (message_id,))  # type: ignore[return-value]


def set_feedback(message_id: str, value: str) -> None:
    if value not in ("up", "down"):
        raise ChatError("Feedback harus 'up' atau 'down'.")
    if repo.one("SELECT id FROM messages WHERE id = ?", (message_id,)) is None:
        raise ChatError("Pesan tidak ditemukan.", 404)
    repo.setting_set("chat.last_feedback", value)
    with database.transaction() as conn:
        conn.execute(
            "INSERT INTO message_feedback(message_id, value, created_at) VALUES(?,?,?)"
            " ON CONFLICT(message_id) DO UPDATE SET value = excluded.value,"
            " created_at = excluded.created_at",
            (message_id, value, now_iso()),
        )


def stop_generation(request_id: str) -> bool:
    return metrics.cancel_active(request_id)


def handle_slash(text: str, conversation_id: str | None) -> dict | None:
    parsed = response_engine.parse_command(text)
    if parsed is None:
        return None
    command, args = parsed
    outcome = response_engine.command_reply(command, args)

    reply = outcome.get("reply", "")
    action = outcome.get("action") or {}
    if action.get("type") == "status":
        info = provider.status(use_cache=False)
        reply = (
            f"Provider: {provider.model_label()}\n"
            f"Status: {'siap' if info['online'] else 'tidak siap'}\n"
            f"Model tersedia: {'ya' if info['model_available'] else 'tidak'}"
        )
    elif action.get("type") == "model":
        info = provider.status(use_cache=False)
        reply = "Model terpasang: " + (", ".join(info["models"]) or "tidak ada")
    elif action.get("type") == "backup":
        from app.backup import backup_manager

        try:
            result = backup_manager.create_backup("command")
            reply = f"Backup terverifikasi dibuat: {result['path']}"
        except backup_manager.BackupError as error:
            reply = f"Backup gagal: {error}"
    elif action.get("type") == "remember":
        from app.memory import memory_manager as mm

        try:
            mm.create_memory(args or "", "personal", "slash command")
            reply = "Disimpan ke memori pribadi."
        except mm.MemoryError as error:
            reply = f"Tidak disimpan: {error}"

    if not conversation_id:
        conversation = create_conversation("chat", text[:60])
        conversation_id = conversation["id"]
    elif not get_conversation(conversation_id):
        conversation = create_conversation("chat", text[:60])
        conversation_id = conversation["id"]

    user_record = _add_message(conversation_id, "user", text)
    assistant_record = (
        _add_message(conversation_id, "assistant", reply) if reply else None
    )
    return {
        "type": "command",
        "handled": True,
        "command": command,
        "reply": reply,
        "action": action,
        "conversation_id": conversation_id,
        "user_message": user_record,
        "assistant_message": assistant_record,
    }
