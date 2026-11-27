"""Router API PANGID AI.

Semua endpoint JSON. Endpoint chat dapat mengembalikan NDJSON streaming.
Akses: loopback dipercaya; perangkat LAN wajib login dengan sesi yang valid.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable
from urllib.parse import quote

from app.ai import chat_service, ollama_client, provider, response_engine, secrets_store
from app.ai.errors import AIError
from app.backup import backup_manager
from app.coding import coding_lab
from app.core import config
from app.core.timeutil import now_iso, now_wib
from app.database import repo
from app.documents import document_service
from app.learning import learning_center
from app.memory import memory_manager
from app.ml_analyst import ml_analyst
from app.security import auth
from app.system import metrics, settings_service, tasks_service

log = logging.getLogger("pangid.api")

PUBLIC_PATHS = {"/api/status", "/api/health", "/api/auth/login", "/api/auth/me"}


@dataclass
class Request:
    method: str
    path: str
    query: dict[str, str]
    body: dict[str, Any] | None
    headers: dict[str, str]
    client_ip: str
    cookies: dict[str, str]
    local: bool
    identity: dict[str, Any] | None = None

    @property
    def token(self) -> str | None:
        return self.cookies.get(config.SESSION_COOKIE)

    @property
    def user_agent(self) -> str:
        return self.headers.get("user-agent", "")


@dataclass
class Response:
    status: int = 200
    payload: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    stream: Iterable[bytes] | None = None
    content_type: str = "application/json; charset=utf-8"


def ok(**data: Any) -> Response:
    return Response(200, {"ok": True, **data})


def error(message: str, status: int = 400, **extra: Any) -> Response:
    return Response(status, {"ok": False, "error": message, **extra})


ROUTES: list[tuple[str, re.Pattern[str], Callable]] = []


def route(method: str, pattern: str):
    compiled = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")

    def decorator(handler: Callable):
        ROUTES.append((method, compiled, handler))
        return handler

    return decorator


def _int_param(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(number, high))


# --------------------------------------------------------------------- status


@route("GET", "/api/status")
def status(req: Request) -> Response:
    info = provider.status()
    return ok(
        app=config.APP_NAME,
        version=config.APP_VERSION,
        model=provider.model_label(),
        provider=provider.active(),
        gemini_key_set=provider.has_gemini_key(),
        time=now_iso(),
        ollama=info,
        local=req.local,
        password_set=auth.password_is_set(),
        lan_enabled=bool(settings_service.get("lan_enabled", 0)),
    )


@route("GET", "/api/health")
def health(req: Request) -> Response:
    return ok(status="healthy", time=now_iso())


@route("GET", "/api/models")
def models(req: Request) -> Response:
    return ok(
        ollama=provider.status(use_cache=False),
        active=provider.model_label(),
        provider=provider.active(),
    )


# ----------------------------------------------------------------------- auth


def _cookie_secure(req: Request) -> bool:
    proto = (req.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    return proto == "https"


def _set_cookie(response: Response, token: str, secure: bool = False) -> None:
    response.headers["Set-Cookie"] = (
        f"{config.SESSION_COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/;"
        f" Max-Age={config.SESSION_DAYS * 86400}"
        + ("; Secure" if secure else "")
    )


@route("GET", "/api/auth/me")
def auth_me(req: Request) -> Response:
    identity = req.identity
    return ok(
        authenticated=bool(identity) or req.local,
        local=req.local,
        password_set=auth.password_is_set(),
        devices=auth.list_devices() if req.local else [],
        lan_enabled=bool(settings_service.get("lan_enabled", 0)),
    )


@route("POST", "/api/auth/login")
def auth_login(req: Request) -> Response:
    body = req.body or {}
    password = str(body.get("password", ""))
    if not password:
        raise auth.AuthError("Password wajib diisi.")
    result = auth.login(
        password,
        req.client_ip,
        req.user_agent,
        str(body.get("device_name", "")) or None,
    )
    response = ok(device=result["device"], remote=result["remote"])
    _set_cookie(response, result["token"], secure=_cookie_secure(req))
    return response


@route("POST", "/api/auth/logout")
def auth_logout(req: Request) -> Response:
    if req.token:
        auth.revoke_session(req.token)
    response = ok()
    response.headers["Set-Cookie"] = (
        f"{config.SESSION_COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"
        + ("; Secure" if _cookie_secure(req) else "")
    )
    return response


@route("GET", "/api/devices")
def devices_list(req: Request) -> Response:
    return ok(devices=auth.list_devices(), sessions=auth.list_sessions())


@route("POST", "/api/devices/{device_id}/approve")
def devices_approve(req: Request, device_id: str) -> Response:
    auth.approve_device(device_id)
    return ok(devices=auth.list_devices())


@route("POST", "/api/devices/{device_id}/revoke")
def devices_revoke(req: Request, device_id: str) -> Response:
    auth.revoke_device(device_id)
    return ok(devices=auth.list_devices())


@route("POST", "/api/security/password")
def security_password(req: Request) -> Response:
    body = req.body or {}
    auth.set_password(
        str(body.get("password", "")), str(body.get("current", "")) or None
    )
    return ok(message="Password diperbarui.")


@route("POST", "/api/security/password/remove")
def security_password_remove(req: Request) -> Response:
    auth.remove_password(str((req.body or {}).get("current", "")))
    return ok(message="Password dihapus dan semua sesi dicabut.")


@route("POST", "/api/sessions/revoke-all")
def sessions_revoke_all(req: Request) -> Response:
    auth.revoke_other_sessions(req.token)
    return ok(sessions=auth.list_sessions())


@route("GET", "/api/audit")
def audit_list(req: Request) -> Response:
    limit = _int_param(req.query.get("limit"), 50, 1, 200)
    return ok(
        logs=repo.rows(
            "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?", (limit,)
        )
    )


# ------------------------------------------------------------------- settings


@route("GET", "/api/settings")
def settings_get(req: Request) -> Response:
    return ok(settings=settings_service.get_all(), themes=list(config.THEMES))


@route("PUT", "/api/settings")
def settings_put(req: Request) -> Response:
    try:
        updated = settings_service.update(req.body or {})
    except ValueError as exc:
        return error(str(exc), 422)
    return ok(settings=updated, restart_required="lan_enabled" in (req.body or {}))


@route("POST", "/api/settings/gemini-key")
def gemini_key_set(req: Request) -> Response:
    body = req.body or {}
    key = str(body.get("key") or "").strip()
    if not 20 <= len(key) <= 300 or " " in key or "\n" in key:
        return error("Format API key tidak masuk akal. Tempel kunci dari Google AI Studio.", 422)
    try:
        provider.set_gemini_key(key)
    except secrets_store.SecretError as exc:
        return error(str(exc), exc.status)
    repo.audit("owner", "settings.gemini_key", None, "API key Gemini disimpan (nilai tidak dicatat).")
    return ok(
        gemini_key_set=True,
        secured=secrets_store.secured(),
        settings=settings_service.get_all(),
    )


@route("DELETE", "/api/settings/gemini-key")
def gemini_key_delete(req: Request) -> Response:
    removed = provider.clear_gemini_key()
    if settings_service.get("ai_provider", "ollama") == "gemini":
        settings_service.update({"ai_provider": "ollama"})
    repo.audit("owner", "settings.gemini_key_delete", None, "API key Gemini dihapus.")
    return ok(
        gemini_key_set=False,
        removed=removed,
        settings=settings_service.get_all(),
        message="API key dihapus. AI kembali ke Ollama lokal.",
    )


@route("GET", "/api/settings/gemini-models")
def gemini_models(req: Request) -> Response:
    """Saran model untuk Settings: daftar live Google + cadangan statis."""

    fallback = list(config.GEMINI_FALLBACK_MODELS)
    if not provider.has_gemini_key():
        return ok(models=[], fallback=fallback)
    try:
        return ok(models=provider.list_gemini_models(), fallback=fallback)
    except AIError as exc:
        return ok(models=[], fallback=fallback, warning=str(exc))


@route("POST", "/api/settings/gemini-test")
def gemini_test(req: Request) -> Response:
    body = req.body or {}
    key = str(body.get("key") or "").strip() or None
    model = str(body.get("model") or "").strip() or None
    try:
        result = provider.test_gemini(key=key, model=model)
    except AIError as exc:
        return error(str(exc), exc.status)
    return ok(result=result)


@route("POST", "/api/onboarding/complete")
def onboarding_complete(req: Request) -> Response:
    settings_service.update({"setup_done": 1, "onboarding_step": 10})
    return ok(settings=settings_service.get_all())


# ------------------------------------------------------------------ dashboard


@route("GET", "/api/bootstrap")
def bootstrap(req: Request) -> Response:
    settings = settings_service.get_all()
    learning = learning_center.overview()
    analytics = learning_center.analytics()
    briefing = tasks_service.briefing()
    return ok(
        app=config.APP_NAME,
        version=config.APP_VERSION,
        model=provider.model_label(),
        provider=provider.active(),
        time=now_iso(),
        settings=settings,
        themes=list(config.THEMES),
        ollama=provider.status(),
        system=metrics.snapshot(),
        learning=learning,
        analytics=analytics,
        briefing=briefing,
        tasks=tasks_service.list_tasks(),
        memory_count=repo.scalar("SELECT COUNT(*) FROM memories WHERE approved = 1") or 0,
        document_count=repo.scalar("SELECT COUNT(*) FROM documents") or 0,
        recent=repo.rows(
            "SELECT role, content, created_at FROM messages"
            " ORDER BY created_at DESC LIMIT 6"
        ),
        password_set=auth.password_is_set(),
        run_status=coding_lab.run_status(),
    )


@route("GET", "/api/system")
def system_snapshot(req: Request) -> Response:
    return ok(system=metrics.snapshot(), ollama=provider.status())


@route("POST", "/api/system/unload-model")
def system_unload(req: Request) -> Response:
    try:
        result = ollama_client.unload_model(provider.ollama_model())
    except ollama_client.OllamaError as exc:
        return error(str(exc), exc.status)
    repo.audit("owner", "system.unload_model", result["model"], None)
    return ok(**result)


@route("POST", "/api/system/cleanup-temp")
def system_cleanup(req: Request) -> Response:
    removed = config.clean_temp()
    return ok(removed=removed)


@route("POST", "/api/system/stop-ai")
def system_stop_ai(req: Request) -> Response:
    cancelled = metrics.cancel_all()
    repo.audit("owner", "system.stop_ai", None, f"{cancelled} generasi dibatalkan")
    return ok(cancelled=cancelled)


# ---------------------------------------------------------------------- chat


@route("GET", "/api/conversations")
def conversations_list(req: Request) -> Response:
    return ok(conversations=chat_service.list_conversations(req.query.get("q", "")))


@route("POST", "/api/conversations")
def conversations_create(req: Request) -> Response:
    body = req.body or {}
    return ok(conversation=chat_service.create_conversation(str(body.get("mode", "chat"))))


@route("PATCH", "/api/conversations/{conversation_id}")
def conversations_rename(req: Request, conversation_id: str) -> Response:
    return ok(
        conversation=chat_service.rename_conversation(
            conversation_id, str((req.body or {}).get("title", ""))
        )
    )


@route("DELETE", "/api/conversations/{conversation_id}")
def conversations_delete(req: Request, conversation_id: str) -> Response:
    chat_service.delete_conversation(conversation_id)
    return ok()


@route("GET", "/api/conversations/{conversation_id}/messages")
def conversation_messages(req: Request, conversation_id: str) -> Response:
    if not chat_service.get_conversation(conversation_id):
        return error("Percakapan tidak ditemukan.", 404)
    return ok(messages=chat_service.messages(conversation_id))


@route("POST", "/api/chat")
def chat_send(req: Request) -> Response:
    body = req.body or {}
    message = str(body.get("message", ""))
    mode = str(body.get("mode", "chat"))
    conversation_id = body.get("conversation_id") or None
    document_id = body.get("document_id") or None
    request_id = str(body.get("request_id", ""))[:64] or now_iso()

    command = chat_service.handle_slash(message, conversation_id)
    if command is not None:
        return ok(**command)

    stream = chat_service.stream_chat(
        request_id=request_id,
        message=message,
        mode=mode,
        conversation_id=conversation_id,
        document_id=document_id,
    )
    response = Response(200, headers={"Cache-Control": "no-store"})
    response.stream = stream
    response.content_type = "application/x-ndjson; charset=utf-8"
    return response


@route("POST", "/api/chat/stop")
def chat_stop(req: Request) -> Response:
    request_id = str((req.body or {}).get("request_id", ""))
    return ok(stopped=chat_service.stop_generation(request_id))


@route("POST", "/api/chat/regenerate")
def chat_regenerate(req: Request) -> Response:
    body = req.body or {}
    stream = chat_service.stream_regenerate(
        request_id=str(body.get("request_id", ""))[:64] or now_iso(),
        conversation_id=str(body.get("conversation_id", "")),
        mode=str(body.get("mode", "chat")),
        document_id=body.get("document_id") or None,
    )
    response = Response(200, headers={"Cache-Control": "no-store"})
    response.stream = stream
    response.content_type = "application/x-ndjson; charset=utf-8"
    return response


@route("PATCH", "/api/messages/{message_id}")
def message_edit(req: Request, message_id: str) -> Response:
    return ok(
        message=chat_service.edit_message(
            message_id, str((req.body or {}).get("content", ""))
        )
    )


@route("POST", "/api/messages/{message_id}/feedback")
def message_feedback(req: Request, message_id: str) -> Response:
    chat_service.set_feedback(message_id, str((req.body or {}).get("value", "")))
    return ok()


# --------------------------------------------------------------------- memory


@route("GET", "/api/memory")
def memory_list(req: Request) -> Response:
    return ok(
        memories=memory_manager.list_memories(
            req.query.get("q", ""), req.query.get("layer", "")
        ),
        paused=memory_manager.is_paused(),
        layers=list(memory_manager.LAYERS),
    )


@route("POST", "/api/memory")
def memory_create(req: Request) -> Response:
    body = req.body or {}
    return ok(
        memory=memory_manager.create_memory(
            str(body.get("content", "")),
            str(body.get("layer", "personal")),
            "ui",
        )
    )


@route("PATCH", "/api/memory/{memory_id}")
def memory_update(req: Request, memory_id: str) -> Response:
    body = req.body or {}
    return ok(
        memory=memory_manager.update_memory(
            memory_id,
            str(body.get("content", "")),
            str(body.get("layer")) if body.get("layer") else None,
        )
    )


@route("DELETE", "/api/memory/{memory_id}")
def memory_delete(req: Request, memory_id: str) -> Response:
    memory_manager.delete_memory(memory_id)
    return ok()


@route("POST", "/api/memory/pause")
def memory_pause(req: Request) -> Response:
    paused = bool((req.body or {}).get("paused"))
    memory_manager.set_paused(paused)
    return ok(paused=paused)


# ------------------------------------------------------------------- learning


@route("GET", "/api/learning")
def learning_overview(req: Request) -> Response:
    return ok(
        learning=learning_center.overview(),
        analytics=learning_center.analytics(),
        flashcards=learning_center.list_flashcards(),
    )


@route("POST", "/api/learning/courses")
def learning_course_create(req: Request) -> Response:
    body = req.body or {}
    return ok(
        course=learning_center.create_course(
            str(body.get("title", "")),
            str(body.get("subject", "Informatika")),
            str(body.get("description", "")),
        )
    )


@route("DELETE", "/api/learning/courses/{course_id}")
def learning_course_delete(req: Request, course_id: str) -> Response:
    learning_center.delete_course(course_id)
    return ok()


@route("POST", "/api/learning/progress")
def learning_progress(req: Request) -> Response:
    body = req.body or {}
    return ok(
        record=learning_center.record_progress(
            str(body.get("topic", "")),
            str(body.get("mastery_level", "sedang_belajar")),
            body.get("score"),
            int(body.get("duration_seconds") or 0),
            str(body.get("notes", "")),
            body.get("course_id") or None,
        )
    )


@route("GET", "/api/learning/flashcards")
def flashcards_list(req: Request) -> Response:
    return ok(flashcards=learning_center.list_flashcards(req.query.get("course_id")))


@route("POST", "/api/learning/flashcards")
def flashcards_create(req: Request) -> Response:
    body = req.body or {}
    return ok(
        flashcard=learning_center.create_flashcard(
            str(body.get("front", "")), str(body.get("back", "")), body.get("course_id")
        )
    )


@route("POST", "/api/learning/flashcards/generate")
def flashcards_generate(req: Request) -> Response:
    body = req.body or {}
    return ok(
        flashcards=learning_center.generate_flashcards(
            str(body.get("topic", "")),
            int(body.get("count") or 5),
            body.get("course_id") or None,
        )
    )


@route("DELETE", "/api/learning/flashcards/{card_id}")
def flashcards_delete(req: Request, card_id: str) -> Response:
    learning_center.delete_flashcard(card_id)
    return ok()


@route("POST", "/api/learning/quiz")
def learning_quiz(req: Request) -> Response:
    body = req.body or {}
    return ok(
        questions=learning_center.generate_quiz(
            str(body.get("topic", "")), int(body.get("count") or 5)
        )
    )


@route("POST", "/api/learning/quiz/submit")
def learning_quiz_submit(req: Request) -> Response:
    body = req.body or {}
    return ok(
        result=learning_center.submit_quiz(
            str(body.get("topic", "")),
            int(body.get("total") or 1),
            int(body.get("correct") or 0),
        )
    )


@route("GET", "/api/learning/analytics")
def learning_analytics(req: Request) -> Response:
    return ok(analytics=learning_center.analytics())


# --------------------------------------------------------------------- coding


@route("GET", "/api/coding/projects")
def coding_projects(req: Request) -> Response:
    return ok(projects=coding_lab.list_projects(), run=coding_lab.run_status())


@route("POST", "/api/coding/projects")
def coding_project_create(req: Request) -> Response:
    body = req.body or {}
    return ok(
        project=coding_lab.create_project(
            str(body.get("name", "")), str(body.get("language", "python"))
        )
    )


@route("DELETE", "/api/coding/projects/{project_id}")
def coding_project_delete(req: Request, project_id: str) -> Response:
    coding_lab.delete_project(project_id)
    return ok()


@route("GET", "/api/coding/projects/{project_id}/files")
def coding_files(req: Request, project_id: str) -> Response:
    return ok(files=coding_lab.list_files(project_id))


@route("POST", "/api/coding/files")
def coding_file_save(req: Request) -> Response:
    body = req.body or {}
    return ok(
        file=coding_lab.save_file(
            str(body.get("project_id", "")),
            str(body.get("name", "")),
            str(body.get("content", "")),
            str(body.get("language", "python")),
        )
    )


@route("GET", "/api/coding/files/{file_id}")
def coding_file_get(req: Request, file_id: str) -> Response:
    return ok(file=coding_lab.get_file(file_id))


@route("DELETE", "/api/coding/files/{file_id}")
def coding_file_delete(req: Request, file_id: str) -> Response:
    coding_lab.delete_file(file_id)
    return ok()


@route("POST", "/api/coding/scan")
def coding_scan(req: Request) -> Response:
    return ok(result=coding_lab.scan(str((req.body or {}).get("code", ""))))


@route("POST", "/api/coding/explain")
def coding_explain(req: Request) -> Response:
    body = req.body or {}
    return ok(
        reply=coding_lab.explain(
            str(body.get("code", "")), str(body.get("language", "python"))
        )
    )


@route("GET", "/api/coding/run-status")
def coding_run_status(req: Request) -> Response:
    return ok(run=coding_lab.run_status())


# ------------------------------------------------------------------ documents


@route("GET", "/api/documents")
def documents_list(req: Request) -> Response:
    return ok(documents=document_service.list_documents())


@route("POST", "/api/documents/upload")
def documents_upload(req: Request) -> Response:
    body = req.body or {}
    document = document_service.upload(
        str(body.get("filename", "")), str(body.get("data", ""))
    )
    return ok(document=document)


@route("GET", "/api/documents/{document_id}")
def documents_get(req: Request, document_id: str) -> Response:
    return ok(document=document_service.get_document(document_id))


@route("DELETE", "/api/documents/{document_id}")
def documents_delete(req: Request, document_id: str) -> Response:
    document_service.delete_document(document_id)
    return ok()


@route("POST", "/api/documents/{document_id}/summarize")
def documents_summarize(req: Request, document_id: str) -> Response:
    body = req.body or {}
    page = body.get("page")
    return ok(
        reply=document_service.summarize(
            document_id,
            int(page) if page not in (None, "", 0) else None,
            str(body.get("instruction", "")),
        )
    )


@route("POST", "/api/documents/{document_id}/flashcards")
def documents_flashcards(req: Request, document_id: str) -> Response:
    count = int((req.body or {}).get("count") or 5)
    return ok(flashcards=document_service.make_flashcards(document_id, count))


# ------------------------------------------------------------------ ML analyst


@route("GET", "/api/ml/knowledge")
def ml_knowledge(req: Request) -> Response:
    return ok(
        records=ml_analyst.knowledge_list(req.query.get("hero", "")),
        topics=ml_analyst.TOPICS,
    )


@route("POST", "/api/ml/knowledge")
def ml_knowledge_add(req: Request) -> Response:
    body = req.body or {}
    return ok(
        record=ml_analyst.add_knowledge(
            str(body.get("kind", "meta")),
            str(body.get("content", "")),
            str(body.get("hero", "")),
            str(body.get("role", "")),
            str(body.get("patch_version", "")),
            str(body.get("source", "")),
        )
    )


@route("DELETE", "/api/ml/knowledge/{record_id}")
def ml_knowledge_delete(req: Request, record_id: str) -> Response:
    ml_analyst.delete_knowledge(record_id)
    return ok()


@route("POST", "/api/ml/analyze")
def ml_analyze(req: Request) -> Response:
    body = req.body or {}
    return ok(
        result=ml_analyst.analyze(
            str(body.get("topic", "hero")),
            str(body.get("question", "")),
            str(body.get("hero", "")),
            str(body.get("role", "")),
            str(body.get("rank", "")),
        )
    )


# --------------------------------------------------------------- tasks/schedule


@route("GET", "/api/tasks")
def tasks_list(req: Request) -> Response:
    return ok(
        tasks=tasks_service.list_tasks(req.query.get("status", "")),
        briefing=tasks_service.briefing(),
    )


@route("POST", "/api/tasks")
def tasks_create(req: Request) -> Response:
    body = req.body or {}
    return ok(
        task=tasks_service.create_task(
            str(body.get("title", "")),
            str(body.get("due_at", "")),
            str(body.get("priority", "normal")),
            str(body.get("notes", "")),
        )
    )


@route("PATCH", "/api/tasks/{task_id}")
def tasks_update(req: Request, task_id: str) -> Response:
    return ok(task=tasks_service.update_task(task_id, req.body or {}))


@route("DELETE", "/api/tasks/{task_id}")
def tasks_delete(req: Request, task_id: str) -> Response:
    tasks_service.delete_task(task_id)
    return ok()


@route("POST", "/api/study/sessions")
def study_session(req: Request) -> Response:
    body = req.body or {}
    return ok(
        session=tasks_service.add_study_session(
            str(body.get("topic", "Belajar")),
            int(body.get("seconds") or 0),
            str(body.get("started_at", "")),
        ),
        briefing=tasks_service.briefing(),
    )


@route("GET", "/api/briefing")
def briefing(req: Request) -> Response:
    return ok(briefing=tasks_service.briefing())


# ------------------------------------------------------------------- backups


@route("GET", "/api/backups")
def backups_list(req: Request) -> Response:
    return ok(backups=backup_manager.list_backups(), auto_enabled=True)


@route("POST", "/api/backups")
def backups_create(req: Request) -> Response:
    label = str((req.body or {}).get("label", "manual"))
    return ok(backup=backup_manager.create_backup(label))


@route("POST", "/api/backups/{backup_id}/restore")
def backups_restore(req: Request, backup_id: str) -> Response:
    return ok(result=backup_manager.restore(backup_id), backups=backup_manager.list_backups())


@route("GET", "/api/backups/{backup_id}/download")
def backups_download(req: Request, backup_id: str) -> Response:
    import os

    record = repo.one("SELECT * FROM backup_records WHERE id = ?", (backup_id,))
    if not record or not os.path.isfile(record["path"]):
        return error("File backup tidak ditemukan.", 404)
    try:
        with open(record["path"], "rb") as handle:
            data = handle.read()
    except OSError:
        return error("File backup tidak dapat dibaca.", 500)
    name = os.path.basename(record["path"])
    return Response(
        200,
        data,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
        content_type="application/octet-stream",
    )


# ------------------------------------------------------------------ dispatch


def _origin_allowed(req: Request) -> bool:
    origin = req.headers.get("origin")
    if not origin:
        return True
    host = req.headers.get("host", "")
    return origin in (f"http://{host}", f"https://{host}")


def dispatch(req: Request) -> Response:
    if req.method not in ("GET", "HEAD") and not _origin_allowed(req):
        return error("Permintaan lintas-origin ditolak.", 403)

    if not req.local:
        identity = auth.session_identity(req.token)
        req.identity = identity
        if req.path not in PUBLIC_PATHS and identity is None:
            return error("Login diperlukan untuk perangkat ini.", 401, auth_required=True)
    else:
        req.identity = auth.session_identity(req.token)

    for method, pattern, handler in ROUTES:
        if method != req.method:
            continue
        match = pattern.match(req.path)
        if not match:
            continue
        try:
            return handler(req, **match.groupdict())
        except (auth.AuthError, memory_manager.MemoryError, learning_center.LearningError,
                coding_lab.CodingError, document_service.DocumentError, ml_analyst.MlError,
                tasks_service.TaskError, backup_manager.BackupError,
                chat_service.ChatError) as exc:
            return error(str(exc), getattr(exc, "status", 400))
        except AIError as exc:
            return error(str(exc), exc.status, code=exc.code)
        except Exception:
            log.exception("Kesalahan tak terduga pada %s %s", req.method, req.path)
            return error("Terjadi kesalahan internal. Periksa logs/pangid.log.", 500)

    return error("Endpoint tidak ditemukan.", 404)
