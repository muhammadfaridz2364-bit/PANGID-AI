"""Pengujian PANGID AI 1.0.

Tes ini menjalankan server nyata pada port acak, database sementara, dan
Ollama tiruan agar alur streaming dapat diuji tanpa model besar.
"""

from __future__ import annotations

import base64
import io
import json
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

from app.ai import chat_service, gemini_client, ollama_client, provider, response_engine
from app.ai.errors import AIError
from app.backup import backup_manager
from app.core import config, timeutil
from app.core.server import create_server, graceful_stop
from app.database import database, repo
from app.documents import document_service
from app.security import auth
from app.system import settings_service

TMP: tempfile.TemporaryDirectory | None = None
PATCHES: list = []
SERVER = None
THREAD: threading.Thread | None = None
BASE = ""


def setUpModule() -> None:  # noqa: N802
    global TMP, PATCHES, SERVER, THREAD, BASE
    TMP = tempfile.TemporaryDirectory()
    root = Path(TMP.name)
    PATCHES = [
        mock.patch.object(config, "DATA_DIR", root / "data"),
        mock.patch.object(config, "DB_PATH", root / "data" / "test.db"),
        mock.patch.object(config, "SECRETS_DIR", root / "data" / "secrets"),
        mock.patch.object(config, "BACKUPS_DIR", root / "data" / "backups"),
        mock.patch.object(config, "DOCUMENTS_DIR", root / "data" / "documents"),
        mock.patch.object(config, "INDEXES_DIR", root / "data" / "indexes"),
        mock.patch.object(config, "TEMP_DIR", root / "temp"),
        mock.patch.object(config, "LOG_DIR", root / "logs"),
    ]
    for patch in PATCHES:
        patch.start()
    config.ensure_dirs()
    database.init_db()
    repo.ensure_owner()

    SERVER = create_server(port=0)
    host, port = SERVER.server_address[:2]
    BASE = f"http://{host}:{port}"
    THREAD = threading.Thread(
        target=SERVER.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
    )
    THREAD.start()


def tearDownModule() -> None:  # noqa: N802
    graceful_stop(SERVER)
    if THREAD:
        THREAD.join(timeout=5)
    database.checkpoint()
    for patch in reversed(PATCHES):
        patch.stop()
    if TMP:
        TMP.cleanup()


def call(method: str, path: str, body=None, headers=None):
    data = None
    request_headers = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        BASE + path, data=data, headers=request_headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        try:
            return error.code, dict(error.headers), error.read()
        finally:
            error.close()


def json_call(method: str, path: str, body=None, headers=None):
    status, response_headers, raw = call(method, path, body, headers)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except ValueError:
        payload = None
    return status, response_headers, payload


class StaticTests(unittest.TestCase):
    def test_status_is_public_and_real(self) -> None:
        status, headers, payload = json_call("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["app"], config.APP_NAME)
        self.assertEqual(payload["version"], config.APP_VERSION)
        self.assertIn("online", payload["ollama"])
        self.assertEqual(headers.get("Cache-Control"), "no-store")

    def test_health(self) -> None:
        status, _, payload = json_call("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "healthy")

    def test_proxy_headers_keep_remote_login_required(self) -> None:
        with mock.patch.object(config, "TRUST_PROXY", True):
            status, _, payload = json_call(
                "GET", "/api/status", headers={"X-Forwarded-For": "203.0.113.9"}
            )
            self.assertEqual(status, 200)
            self.assertFalse(payload["local"])

            status, _, payload = json_call("GET", "/api/status")
            self.assertEqual(status, 200)
            self.assertTrue(payload["local"])

    def test_frontend_and_assets(self) -> None:
        for path, needle in (
            ("/", b"PANGID AI"),
            ("/css/main.css", b"data-theme"),
            ("/js/core.js", b"PAGES"),
            ("/js/chat.js", b"streamRequest"),
            ("/assets/icons/favicon.svg", b"svg"),
        ):
            status, headers, body = call("GET", path)
            self.assertEqual(status, 200, path)
            self.assertIn(needle, body)
            self.assertIn("Content-Security-Policy", headers)
            self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")

    def test_bundled_fonts_are_served(self) -> None:
        for name in ("inter-latin.woff2", "fraunces-latin.woff2",
                     "space-grotesk-latin.woff2", "source-serif-4-latin.woff2"):
            status, headers, body = call("GET", f"/assets/fonts/{name}")
            self.assertEqual(status, 200, name)
            self.assertEqual(headers.get("Content-Type"), "font/woff2")
            self.assertGreater(len(body), 10_000, name)

    def test_server_header(self) -> None:
        _, headers, _ = call("GET", "/api/health")
        self.assertEqual(headers.get("Server"), "PangidAI/1.0")

    def test_path_traversal_blocked(self) -> None:
        status, _, _ = call("GET", "/%2e%2e/main.py")
        self.assertEqual(status, 404)

    def test_unknown_api_route(self) -> None:
        status, _, payload = json_call("GET", "/api/tidak-ada")
        self.assertEqual(status, 404)
        self.assertFalse(payload["ok"])

    def test_cross_origin_mutation_rejected(self) -> None:
        status, _, payload = json_call(
            "POST",
            "/api/tasks",
            {"title": "uji"},
            headers={"Origin": "http://evil.example"},
        )
        self.assertEqual(status, 403)
        self.assertFalse(payload["ok"])

    def test_bootstrap(self) -> None:
        status, _, payload = json_call("GET", "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertIn("settings", payload)
        self.assertIn("system", payload)
        self.assertIn("learning", payload)
        self.assertFalse(payload["run_status"]["available"])


class SettingsTests(unittest.TestCase):
    def test_update_theme_and_goals(self) -> None:
        status, _, payload = json_call(
            "PUT",
            "/api/settings",
            {"theme": "dark", "daily_goal_minutes": 90, "greeting_name": "Tester"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["settings"]["theme"], "dark")
        self.assertEqual(payload["settings"]["daily_goal_minutes"], 90)
        self.assertEqual(payload["settings"]["greeting_name"], "Tester")
        json_call("PUT", "/api/settings", {"theme": "matrix"})

    def test_invalid_theme_rejected(self) -> None:
        status, _, payload = json_call("PUT", "/api/settings", {"theme": "neon"})
        self.assertEqual(status, 422)
        self.assertFalse(payload["ok"])

    def test_font_style(self) -> None:
        status, _, payload = json_call("PUT", "/api/settings", {"font_style": "serif"})
        self.assertEqual(status, 200)
        self.assertEqual(payload["settings"]["font_style"], "serif")
        status, _, payload = json_call("PUT", "/api/settings", {"font_style": "comic"})
        self.assertEqual(status, 422)
        json_call("PUT", "/api/settings", {"font_style": "classic"})

    def test_dashboard_widgets_are_compact_by_default(self) -> None:
        from app.database import database

        with database.transaction() as conn:
            conn.execute("DELETE FROM settings WHERE key = 'dashboard_widgets'")
        widgets = settings_service.get_all()["dashboard_widgets"]
        self.assertEqual(widgets, settings_service.DEFAULT_WIDGETS)
        self.assertEqual(len(widgets), 5)

        # Pengguna lama yang masih memakai daftar penuh otomatis menjadi ringkas.
        repo.setting_set("dashboard_widgets", settings_service.LEGACY_DEFAULT_WIDGETS)
        self.assertEqual(
            settings_service.get_all()["dashboard_widgets"], settings_service.DEFAULT_WIDGETS
        )

    def test_hidden_widget_can_still_be_enabled(self) -> None:
        status, _, payload = json_call(
            "PUT", "/api/settings", {"dashboard_widgets": ["welcome", "system", "analytics"]}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            payload["settings"]["dashboard_widgets"], ["welcome", "system", "analytics"]
        )
        status, _, payload = json_call(
            "PUT", "/api/settings", {"dashboard_widgets": settings_service.DEFAULT_WIDGETS}
        )
        self.assertEqual(status, 200)

    def test_lan_requires_password(self) -> None:
        auth.remove_password("apa-saja") if False else None
        if not auth.password_is_set():
            status, _, payload = json_call("PUT", "/api/settings", {"lan_enabled": 1})
            self.assertEqual(status, 422)
            self.assertIn("password", payload["error"].lower())


class MemoryTests(unittest.TestCase):
    def test_memory_crud_and_sensitive_block(self) -> None:
        status, _, payload = json_call(
            "POST",
            "/api/memory",
            {"content": "Saya lebih suka penjelasan bertahap", "layer": "personal"},
        )
        self.assertEqual(status, 200)
        memory_id = payload["memory"]["id"]

        status, _, payload = json_call("GET", "/api/memory?q=bertahap")
        self.assertEqual(status, 200)
        self.assertTrue(any(item["id"] == memory_id for item in payload["memories"]))

        status, _, payload = json_call(
            "PATCH", f"/api/memory/{memory_id}", {"content": "Lebih suka contoh kode"}
        )
        self.assertEqual(status, 200)
        self.assertIn("contoh", payload["memory"]["content"])

        status, _, payload = json_call(
            "POST", "/api/memory", {"content": "password saya adalah rahasia"}
        )
        self.assertEqual(status, 422)
        self.assertIn("sensitif", payload["error"].lower())

        status, _, _ = json_call("DELETE", f"/api/memory/{memory_id}")
        self.assertEqual(status, 200)

    def test_pause_and_resume(self) -> None:
        status, _, payload = json_call("POST", "/api/memory/pause", {"paused": True})
        self.assertEqual(status, 200)
        self.assertTrue(payload["paused"])
        status, _, payload = json_call("POST", "/api/memory", {"content": "saat dijeda"})
        self.assertEqual(status, 409)
        json_call("POST", "/api/memory/pause", {"paused": False})


class TaskTests(unittest.TestCase):
    def test_task_flow_and_study_session(self) -> None:
        status, _, payload = json_call(
            "POST",
            "/api/tasks",
            {"title": "Belajar SQL", "due_at": "2026-12-01T19:00:00+07:00",
             "priority": "tinggi"},
        )
        self.assertEqual(status, 200)
        task_id = payload["task"]["id"]

        status, _, payload = json_call("GET", "/api/tasks")
        self.assertEqual(status, 200)
        self.assertTrue(any(task["id"] == task_id for task in payload["tasks"]))

        status, _, payload = json_call(
            "PATCH", f"/api/tasks/{task_id}", {"status": "selesai"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["task"]["status"], "selesai")

        status, _, payload = json_call(
            "POST",
            "/api/study/sessions",
            {"topic": "SQL", "seconds": 600,
             "started_at": timeutil.now_iso()},
        )
        self.assertEqual(status, 200)
        self.assertGreaterEqual(payload["briefing"]["minutes_today"], 10)

        status, _, _ = json_call("DELETE", f"/api/tasks/{task_id}")
        self.assertEqual(status, 200)

    def test_invalid_due_date(self) -> None:
        status, _, payload = json_call(
            "POST", "/api/tasks", {"title": "x", "due_at": "besok sore"}
        )
        self.assertEqual(status, 400)


class LearningTests(unittest.TestCase):
    def test_course_progress_flashcard_and_quiz_submit(self) -> None:
        status, _, payload = json_call(
            "POST", "/api/learning/courses", {"title": "Struktur Data", "subject": "Informatika"}
        )
        self.assertEqual(status, 200)
        course_id = payload["course"]["id"]

        status, _, payload = json_call(
            "POST",
            "/api/learning/progress",
            {"topic": "Stack", "mastery_level": "memahami", "duration_seconds": 1200,
             "course_id": course_id},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["record"]["mastery_level"], "memahami")

        status, _, payload = json_call(
            "POST", "/api/learning/flashcards",
            {"front": "Apa itu stack?", "back": "LIFO", "course_id": course_id},
        )
        self.assertEqual(status, 200)

        status, _, payload = json_call(
            "POST", "/api/learning/quiz/submit",
            {"topic": "Stack", "total": 5, "correct": 4},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["result"]["score"], 80.0)

        status, _, payload = json_call("GET", "/api/learning")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(payload["learning"]["courses"]), 1)
        self.assertTrue(payload["analytics"]["series"])

        json_call("DELETE", f"/api/learning/courses/{course_id}")


class CodingTests(unittest.TestCase):
    def test_project_file_scan_and_run_disabled(self) -> None:
        status, _, payload = json_call(
            "POST", "/api/coding/projects", {"name": "Latihan", "language": "python"}
        )
        self.assertEqual(status, 200)
        project_id = payload["project"]["id"]

        status, _, payload = json_call(
            "POST",
            "/api/coding/files",
            {
                "project_id": project_id,
                "name": "main.py",
                "language": "python",
                "content": "import os\nos.system('dir')\npassword = 'abc123'\n",
            },
        )
        self.assertEqual(status, 200)
        file_id = payload["file"]["id"]

        status, _, payload = json_call("GET", f"/api/coding/files/{file_id}")
        self.assertEqual(status, 200)
        self.assertIn("os.system", payload["file"]["content"])

        status, _, payload = json_call(
            "POST", "/api/coding/scan", {"code": "import os\nos.system('dir')\n"}
        )
        self.assertEqual(status, 200)
        severities = {finding["severity"] for finding in payload["result"]["findings"]}
        self.assertIn("high", severities)

        status, _, payload = json_call("GET", "/api/coding/run-status")
        self.assertFalse(payload["run"]["available"])

        status, _, _ = json_call("DELETE", f"/api/coding/projects/{project_id}")
        self.assertEqual(status, 200)


class DocumentTests(unittest.TestCase):
    def test_text_upload(self) -> None:
        content = b"Bab 1: Pengantar Algoritma\nAlgoritma adalah urutan langkah."
        status, _, payload = json_call(
            "POST",
            "/api/documents/upload",
            {"filename": "catatan.txt", "data": base64.b64encode(content).decode()},
        )
        self.assertEqual(status, 200)
        document = payload["document"]
        self.assertEqual(document["status"], "terbaca")
        self.assertIn("Pengantar Algoritma", document["content"])

        status, _, payload = json_call("GET", "/api/documents")
        self.assertTrue(any(item["id"] == document["id"] for item in payload["documents"]))

        status, _, _ = json_call("DELETE", f"/api/documents/{document['id']}")
        self.assertEqual(status, 200)

    def test_pptx_upload(self) -> None:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(
                "ppt/slides/slide1.xml",
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                "<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>Halo Slide</a:t>"
                "</a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>",
            )
            archive.writestr(
                "ppt/slides/slide2.xml",
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                "<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>Slide Kedua</a:t>"
                "</a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>",
            )

        status, _, payload = json_call(
            "POST",
            "/api/documents/upload",
            {"filename": "materi.pptx", "data": base64.b64encode(buffer.getvalue()).decode()},
        )
        self.assertEqual(status, 200)
        document = payload["document"]
        self.assertEqual(document["pages"], 2)
        self.assertIn("[Halaman 1]", document["content"])
        self.assertIn("Halo Slide", document["content"])
        self.assertIn("Slide Kedua", document["content"])
        json_call("DELETE", f"/api/documents/{document['id']}")

    def test_pdf_extraction(self) -> None:
        pdf = (
            b"%PDF-1.4\n"
            b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
            b"3 0 obj<</Type/Page/Parent 2 0 R/Contents 4 0 R>>endobj\n"
            b"4 0 obj<</Length 44>>stream\n"
            b"BT /F1 12 Tf 72 720 Td (Halo Dunia) Tj ET\n"
            b"endstream endobj\n"
            b"trailer<</Root 1 0 R>>\n%%EOF\n"
        )
        pages, mapped = document_service.extract_pdf(pdf)
        self.assertTrue(mapped)
        self.assertIn("Halo Dunia", pages[0])

    def test_unsupported_format_rejected(self) -> None:
        status, _, payload = json_call(
            "POST",
            "/api/documents/upload",
            {"filename": "materi.doc", "data": base64.b64encode(b"x").decode()},
        )
        self.assertEqual(status, 400)


class BackupTests(unittest.TestCase):
    def test_backup_download_and_restore(self) -> None:
        status, _, payload = json_call("POST", "/api/backups", {"label": "uji"})
        self.assertEqual(status, 200)
        backup = payload["backup"]
        self.assertTrue(backup["verified"])
        self.assertTrue(Path(backup["path"]).is_file())

        status, headers, raw = call("GET", f"/api/backups/{backup['id']}/download")
        self.assertEqual(status, 200)
        self.assertGreater(len(raw), 0)
        self.assertIn("attachment", headers.get("Content-Disposition", ""))

        status, _, payload = json_call(
            "POST", f"/api/backups/{backup['id']}/restore"
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["result"]["restored"])
        self.assertEqual(database.schema_version(), 2)

    def test_restore_missing_backup(self) -> None:
        status, _, payload = json_call("POST", "/api/backups/tidak-ada/restore")
        self.assertEqual(status, 404)

    def test_auto_daily_skips_recent_backup(self) -> None:
        backup_manager.create_backup("uji-auto")
        self.assertIsNone(backup_manager.auto_daily())

    def test_run_due_creates_backup_when_due(self) -> None:
        with database.connection() as conn:
            conn.execute("DELETE FROM backup_records")
        created = backup_manager.run_due()
        self.assertIsNotNone(created)
        self.assertTrue(created["verified"])
        self.assertTrue(Path(created["path"]).is_file())

    def test_scheduler_backs_up_in_background(self) -> None:
        with database.connection() as conn:
            conn.execute("DELETE FROM backup_records")
        stop = threading.Event()
        thread = backup_manager.start_daily_scheduler(interval=0.05, stop_event=stop)
        try:
            deadline = time.time() + 5
            while time.time() < deadline and not repo.rows(
                "SELECT id FROM backup_records"
            ):
                time.sleep(0.05)
        finally:
            stop.set()
            thread.join(timeout=5)
        self.assertTrue(repo.rows("SELECT id FROM backup_records"))
        self.assertFalse(thread.is_alive(), "thread harus berhenti setelah stop_event")


class AuthTests(unittest.TestCase):
    def test_password_hashing(self) -> None:
        hashed = auth.hash_password("rahasia-123")
        self.assertTrue(hashed.startswith("pbkdf2_sha256$"))
        self.assertNotIn("rahasia-123", hashed)
        self.assertTrue(auth.verify_password("rahasia-123", hashed))
        self.assertFalse(auth.verify_password("salah", hashed))

    def test_session_device_approval_flow(self) -> None:
        auth.set_password("rahasia-123")
        try:
            remote_ip = "192.168.1.50"
            with self.assertRaises(auth.AuthError) as pending:
                auth.login("rahasia-123", remote_ip, "TestAgent")
            self.assertEqual(pending.exception.status, 403)

            device = repo.one(
                "SELECT * FROM devices WHERE last_ip = ?", (remote_ip,)
            )
            self.assertIsNotNone(device)
            auth.approve_device(device["id"])

            result = auth.login("rahasia-123", remote_ip, "TestAgent")
            self.assertTrue(result["token"])
            identity = auth.session_identity(result["token"])
            self.assertIsNotNone(identity)

            auth.revoke_device(device["id"])
            self.assertIsNone(auth.session_identity(result["token"]))
        finally:
            auth.remove_password("rahasia-123")
        self.assertFalse(auth.password_is_set())

    def test_https_proxy_sets_secure_session_cookie(self) -> None:
        auth.set_password("rahasia-123")
        try:
            status, headers, payload = json_call(
                "POST",
                "/api/auth/login",
                {"password": "rahasia-123"},
                headers={"X-Forwarded-Proto": "https"},
            )
            self.assertEqual(status, 200)
            self.assertTrue(payload["ok"])
            self.assertIn("Secure", headers.get("Set-Cookie", ""))
        finally:
            auth.remove_password("rahasia-123")

    def test_expired_session_is_rejected(self) -> None:
        owner = repo.ensure_owner()
        token = auth.create_session(owner, None, "127.0.0.1")
        repo.update(
            "UPDATE sessions SET expires_at = ? WHERE token_hash != ''",
            ((timeutil.now_wib() - timedelta(days=1)).isoformat(timespec="seconds"),),
        )
        self.assertIsNone(auth.session_identity(token))


class ChatTests(unittest.TestCase):
    @staticmethod
    def fake_stream(text: str):
        def generator(messages, model=None, cancel=None):
            for chunk in (text[:4], text[4:]):
                yield chunk
        return generator

    def _send(self, message: str, conversation_id: str | None = None):
        with mock.patch.object(
            ollama_client, "chat_stream", self.fake_stream("Jawaban lokal dari PANGID.")
        ):
            status, _, raw = call(
                "POST",
                "/api/chat",
                {"message": message, "mode": "mentor",
                 "conversation_id": conversation_id, "request_id": "req-test"},
            )
        self.assertEqual(status, 200)
        events = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        return events

    def test_streaming_chat_and_history(self) -> None:
        events = self._send("Halo PANGID")
        types = [event["type"] for event in events]
        self.assertIn("meta", types)
        self.assertIn("delta", types)
        self.assertIn("done", types)
        done = next(event for event in events if event["type"] == "done")
        conversation_id = events[0]["conversation_id"]
        self.assertEqual(done["message"]["role"], "assistant")

        status, _, payload = json_call(
            "GET", f"/api/conversations/{conversation_id}/messages"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["messages"]), 2)
        self.assertEqual(payload["messages"][0]["content"], "Halo PANGID")

    def test_slash_command_without_ai(self) -> None:
        status, _, payload = json_call(
            "POST", "/api/chat", {"message": "/time", "mode": "chat"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["type"], "command")
        self.assertIn("WIB", payload["reply"])

    def test_edit_regenerate_and_feedback(self) -> None:
        events = self._send("Tolong jelaskan stack")
        conversation_id = events[0]["conversation_id"]
        done = next(event for event in events if event["type"] == "done")
        assistant_id = done["message"]["id"]

        status, _, payload = json_call(
            "POST", f"/api/messages/{assistant_id}/feedback", {"value": "up"}
        )
        self.assertEqual(status, 200)
        status, _, payload = json_call(
            "GET", f"/api/conversations/{conversation_id}/messages"
        )
        self.assertEqual(payload["messages"][-1]["feedback"], "up")

        user_id = payload["messages"][0]["id"]
        status, _, _ = json_call(
            "PATCH", f"/api/messages/{user_id}", {"content": "Tolong jelaskan queue"}
        )
        self.assertEqual(status, 200)

        with mock.patch.object(
            ollama_client, "chat_stream", self.fake_stream("Jawaban baru.")
        ):
            status, _, raw = call(
                "POST",
                "/api/chat/regenerate",
                {"conversation_id": conversation_id, "mode": "mentor",
                 "request_id": "req-regen"},
            )
        self.assertEqual(status, 200)
        events = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        self.assertTrue(any(event["type"] == "done" for event in events))

        status, _, payload = json_call(
            "GET", f"/api/conversations/{conversation_id}/messages"
        )
        self.assertEqual(len(payload["messages"]), 2)
        self.assertEqual(payload["messages"][1]["content"], "Jawaban baru.")

    def test_continuation_message_is_expanded(self) -> None:
        history = [
            {"role": "user", "content": "Sebutkan tiga langkah belajar algoritma."},
            {"role": "assistant", "content": "1. Pahami konsep. 2. Latih logika. 3. Terapkan."},
        ]
        messages = response_engine.build_messages("mentor", history, "gas")
        self.assertEqual(messages[-1]["role"], "user")
        self.assertEqual(messages[-1]["content"], response_engine.CONTINUATION_PROMPT)

        plain = response_engine.build_messages("mentor", history, "gas alam itu apa")
        self.assertEqual(plain[-1]["content"], "gas alam itu apa")

    def test_continuation_without_history_is_not_rewritten(self) -> None:
        messages = response_engine.build_messages("mentor", [], "gas")
        self.assertEqual(messages[-1]["content"], "gas")

    def test_history_window_respects_char_budget(self) -> None:
        history = [
            {"role": "user", "content": "x" * 3000},
            {"role": "assistant", "content": "y" * 3000},
            {"role": "user", "content": "pesan terbaru"},
            {"role": "assistant", "content": "jawaban terbaru"},
        ]
        messages = response_engine.build_messages("chat", history, "lanjut")
        contents = [item["content"] for item in messages[1:]]
        self.assertIn("pesan terbaru", contents)
        self.assertIn("jawaban terbaru", contents)
        self.assertNotIn("x" * 3000, contents)

    def test_continuation_reaches_ollama_expanded(self) -> None:
        captured: list[list[dict]] = []

        def capturing(messages, model=None, cancel=None):
            captured.append(messages)
            yield "Lanjutan jawaban."

        events = self._send("Halo PANGID")
        conversation_id = events[0]["conversation_id"]
        with mock.patch.object(ollama_client, "chat_stream", capturing):
            call(
                "POST",
                "/api/chat",
                {"message": "gas", "mode": "mentor",
                 "conversation_id": conversation_id, "request_id": "req-lanjut"},
            )
        sent = captured[0]
        self.assertIn("Halo PANGID", [item["content"] for item in sent])
        self.assertEqual(sent[-1]["content"], response_engine.CONTINUATION_PROMPT)

    def test_stop_generation(self) -> None:
        status, _, payload = json_call(
            "POST", "/api/chat/stop", {"request_id": "tidak-aktif"}
        )
        self.assertEqual(status, 200)
        self.assertFalse(payload["stopped"])

    def test_ollama_offline_is_reported(self) -> None:
        def failing(messages, model=None, cancel=None):
            raise ollama_client.OllamaError("Ollama tidak aktif.", 503, "ollama_offline")
            yield ""  # pragma: no cover

        with mock.patch.object(ollama_client, "chat_stream", failing):
            status, _, raw = call(
                "POST", "/api/chat", {"message": "halo", "mode": "chat"}
            )
        self.assertEqual(status, 200)
        events = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        self.assertTrue(any(event["type"] == "error" for event in events))


class ProviderTests(unittest.TestCase):
    def tearDown(self) -> None:
        settings_service.update(
            {"ai_provider": "ollama", "gemini_model": config.GEMINI_MODEL}
        )
        provider.clear_gemini_key()

    def test_default_provider_is_ollama(self) -> None:
        status, _, payload = json_call("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(payload["provider"], "ollama")
        self.assertIn("Ollama", payload["model"])
        self.assertFalse(payload["gemini_key_set"])
        self.assertEqual(settings_service.get("ai_provider"), "ollama")

    def test_gemini_key_stored_but_never_returned(self) -> None:
        key = "AIza" + "x" * 32
        status, _, payload = json_call("POST", "/api/settings/gemini-key", {"key": key})
        self.assertEqual(status, 200)
        self.assertTrue(payload["gemini_key_set"])

        status, _, raw = call("GET", "/api/settings")
        self.assertEqual(status, 200)
        self.assertNotIn(key.encode(), raw)
        self.assertTrue(json.loads(raw)["settings"]["gemini_key_set"])

        status, _, payload = json_call("POST", "/api/settings/gemini-key", {"key": "pendek"})
        self.assertEqual(status, 422)

    def test_invalid_provider_rejected(self) -> None:
        status, _, _ = json_call("PUT", "/api/settings", {"ai_provider": "openai"})
        self.assertEqual(status, 422)
        status, _, _ = json_call("PUT", "/api/settings", {"gemini_model": "nama model salah"})
        self.assertEqual(status, 422)

    def test_default_gemini_model_is_not_legacy(self) -> None:
        self.assertEqual(
            settings_service.DEFAULTS["gemini_model"], config.GEMINI_MODEL
        )
        self.assertNotEqual(config.GEMINI_MODEL, settings_service.OLD_GEMINI_DEFAULT)

    def test_gemini_model_suggestions_fall_back_without_key(self) -> None:
        status, _, payload = json_call("GET", "/api/settings/gemini-models")
        self.assertEqual(status, 200)
        self.assertEqual(payload["models"], [])
        self.assertEqual(payload["fallback"], list(config.GEMINI_FALLBACK_MODELS))

    def test_gemini_model_suggestions_come_from_google(self) -> None:
        json_call("POST", "/api/settings/gemini-key", {"key": "AIza" + "z" * 32})
        with mock.patch.object(
            gemini_client, "list_models", return_value=["gemini-3.8-flash"]
        ):
            status, _, payload = json_call("GET", "/api/settings/gemini-models")
        self.assertEqual(status, 200)
        self.assertEqual(payload["models"], ["gemini-3.8-flash"])

    def test_gemini_model_suggestions_survive_google_failure(self) -> None:
        json_call("POST", "/api/settings/gemini-key", {"key": "AIza" + "z" * 32})
        with mock.patch.object(
            gemini_client,
            "list_models",
            side_effect=AIError("Tidak dapat menghubungi Gemini.", 503, "gemini_offline"),
        ):
            status, _, payload = json_call("GET", "/api/settings/gemini-models")
        self.assertEqual(status, 200)
        self.assertEqual(payload["models"], [])
        self.assertEqual(payload["fallback"], list(config.GEMINI_FALLBACK_MODELS))
        self.assertIn("Gemini", payload["warning"])

    def test_old_gemini_default_migrates_once(self) -> None:
        repo.setting_set("gemini_model", settings_service.OLD_GEMINI_DEFAULT)
        repo.setting_set(settings_service.GEMINI_MIGRATION_KEY, 0)
        self.assertTrue(settings_service.migrate_defaults())
        self.assertEqual(repo.setting_get("gemini_model"), config.GEMINI_MODEL)
        self.assertEqual(provider.gemini_model(), config.GEMINI_MODEL)
        # Migrasi tidak berulang, jadi pilihan berikutnya tidak ikut ditimpa.
        self.assertFalse(settings_service.migrate_defaults())

    def test_deliberate_gemini_model_choice_is_honored(self) -> None:
        repo.setting_set(settings_service.GEMINI_MIGRATION_KEY, 1)
        settings_service.update(
            {"gemini_model": settings_service.OLD_GEMINI_DEFAULT}
        )
        self.assertEqual(
            settings_service.get("gemini_model"), settings_service.OLD_GEMINI_DEFAULT
        )
        self.assertEqual(
            settings_service.get_all()["gemini_model"], settings_service.OLD_GEMINI_DEFAULT
        )
        self.assertEqual(
            provider.gemini_model(), settings_service.OLD_GEMINI_DEFAULT
        )
        self.assertFalse(settings_service.migrate_defaults())

    def test_chat_uses_gemini_when_selected(self) -> None:
        json_call("POST", "/api/settings/gemini-key", {"key": "AIza" + "y" * 32})
        status, _, payload = json_call(
            "PUT", "/api/settings",
            {"ai_provider": "gemini", "gemini_model": "gemini-3.5-flash-lite"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["settings"]["ai_provider"], "gemini")

        def fake_stream(messages, api_key, model=None, cancel=None):
            self.assertTrue(api_key.startswith("AIza"))
            self.assertEqual(model, "gemini-3.5-flash-lite")
            yield "Jawaban dari Gemini."

        with mock.patch.object(gemini_client, "chat_stream", fake_stream):
            status, _, raw = call(
                "POST", "/api/chat",
                {"message": "halo gemini", "mode": "chat", "request_id": "gemini-ok"},
            )
        self.assertEqual(status, 200)
        events = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        done = next(event for event in events if event["type"] == "done")
        self.assertEqual(done["message"]["content"], "Jawaban dari Gemini.")

    def test_gemini_without_key_reports_clear_error(self) -> None:
        settings_service.update({"ai_provider": "gemini"})
        status, _, raw = call(
            "POST", "/api/chat", {"message": "halo", "mode": "chat", "request_id": "gemini-nokey"}
        )
        self.assertEqual(status, 200)
        events = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        errors = [event for event in events if event["type"] == "error"]
        self.assertTrue(errors)
        self.assertEqual(errors[0]["code"], "gemini_key_missing")
        self.assertIn("Settings", errors[0]["message"])

    def test_delete_key_returns_to_ollama(self) -> None:
        json_call("POST", "/api/settings/gemini-key", {"key": "AIza" + "z" * 32})
        settings_service.update({"ai_provider": "gemini"})
        status, _, payload = json_call("DELETE", "/api/settings/gemini-key")
        self.assertEqual(status, 200)
        self.assertFalse(payload["gemini_key_set"])
        self.assertEqual(payload["settings"]["ai_provider"], "ollama")


class MigrationTests(unittest.TestCase):
    def test_legacy_messages_are_imported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            db_file = root / "data" / "legacy.db"
            conn = sqlite3.connect(db_file)
            try:
                conn.execute(
                    "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " mode TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL,"
                    " created_at TEXT NOT NULL)"
                )
                conn.execute(
                    "INSERT INTO messages(mode, role, content, created_at)"
                    " VALUES('chat','user','halo lama','2026-11-20T10:00:00+07:00')"
                )
                conn.commit()
            finally:
                conn.close()

            patches = [
                mock.patch.object(config, "DATA_DIR", root / "data"),
                mock.patch.object(config, "DB_PATH", db_file),
                mock.patch.object(config, "BACKUPS_DIR", root / "data" / "backups"),
            ]
            for patch in patches:
                patch.start()
            try:
                self.assertEqual(database.init_db(), 2)
                with database.connection() as live:
                    count = live.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
                    tables = {
                        row["name"]
                        for row in live.execute(
                            "SELECT name FROM sqlite_master WHERE type = 'table'"
                        )
                    }
                self.assertEqual(count, 1)
                self.assertIn("legacy_messages_imported", tables)
            finally:
                database.checkpoint()
                for patch in reversed(patches):
                    patch.stop()


class ConfigTests(unittest.TestCase):
    def test_container_host_bind(self) -> None:
        with mock.patch.dict("os.environ", {"PANGID_HOST": "0.0.0.0"}):
            self.assertEqual(config.resolve_host(False), "0.0.0.0")

    def test_loopback_host_bind(self) -> None:
        with mock.patch.dict("os.environ", {"PANGID_HOST": "127.0.0.1"}):
            self.assertEqual(config.resolve_host(False), "127.0.0.1")


class TimeTests(unittest.TestCase):
    def test_wib(self) -> None:
        self.assertEqual(timeutil.now_wib().utcoffset(), timedelta(hours=7))
        self.assertTrue(timeutil.now_iso().endswith("+07:00"))


if __name__ == "__main__":
    unittest.main()
