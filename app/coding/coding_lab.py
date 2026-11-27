"""Coding Lab.

Eksekusi kode TIDAK tersedia karena belum ada isolasi (sandbox) yang teruji.
Fitur yang tersedia: editor file, penjelasan kode oleh AI, dan pemindai
keamanan statis berbasis pola.
"""

from __future__ import annotations

import re
from typing import Any

from app.ai import provider
from app.ai.errors import AIError
from app.core.timeutil import now_iso
from app.database import database, repo

LANGUAGES = ["python", "javascript", "html", "css", "java", "c", "cpp"]

SECURITY_PATTERNS = [
    (r"\beval\s*\(", "high", "eval() mengeksekusi string sebagai kode."),
    (r"\bexec\s*\(", "high", "exec() mengeksekusi string sebagai kode."),
    (r"os\.system\s*\(", "high", "os.system menjalankan perintah shell."),
    (r"subprocess\.(?:call|run|Popen|check_output)\s*\(", "medium",
     "Pastikan shell=False dan argumen tidak berasal dari input pengguna."),
    (r"pickle\.loads?\s*\(", "high", "Unpickling data tak tepercaya dapat menjalankan kode."),
    (r"yaml\.load\s*\((?![^)]*Loader)", "medium", "Gunakan yaml.safe_load."),
    (r"SELECT\s+.*\+\s*", "high", "Kueri SQL yang digabung string rawan SQL injection."),
    (r"f\"SELECT|f'SELECT", "high", "Kueri SQL f-string rawan SQL injection."),
    (r"innerHTML\s*=", "medium", "innerHTML dengan input pengguna rawan XSS."),
    (r"document\.write\s*\(", "medium", "document.write dapat menjadi celah XSS."),
    (r"verify\s*=\s*False", "high", "Verifikasi TLS dinonaktifkan."),
    (r"chmod\s+777|0o777", "medium", "Izin file terlalu terbuka."),
    (r"password\s*=\s*['\"][^'\"]+['\"]", "high", "Password tampak ditulis langsung di kode."),
    (r"api[_-]?key\s*=\s*['\"][^'\"]+['\"]", "high", "API key tampak ditulis langsung di kode."),
]


class CodingError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def list_projects() -> list[dict]:
    return repo.rows("SELECT * FROM projects ORDER BY updated_at DESC")


def create_project(name: str, language: str = "python") -> dict:
    name = name.strip()
    if not name:
        raise CodingError("Nama proyek wajib diisi.")
    if language not in LANGUAGES:
        raise CodingError("Bahasa tidak didukung.")
    project_id = database.new_id()
    stamp = now_iso()
    repo.insert(
        "INSERT INTO projects(id, name, language, created_at, updated_at)"
        " VALUES(?,?,?,?,?)",
        (project_id, name[:120], language, stamp, stamp),
    )
    return repo.one("SELECT * FROM projects WHERE id = ?", (project_id,))  # type: ignore[return-value]


def delete_project(project_id: str) -> None:
    if repo.delete("DELETE FROM projects WHERE id = ?", (project_id,)) == 0:
        raise CodingError("Proyek tidak ditemukan.", 404)


def list_files(project_id: str) -> list[dict]:
    return repo.rows(
        "SELECT id, project_id, name, language, updated_at FROM code_files"
        " WHERE project_id = ? ORDER BY name",
        (project_id,),
    )


def get_file(file_id: str) -> dict:
    row = repo.one("SELECT * FROM code_files WHERE id = ?", (file_id,))
    if not row:
        raise CodingError("File tidak ditemukan.", 404)
    return row


def save_file(
    project_id: str, name: str, content: str, language: str = "python"
) -> dict:
    name = name.strip()
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise CodingError("Nama file tidak valid (tanpa folder, bukan file tersembunyi).")
    if language not in LANGUAGES:
        raise CodingError("Bahasa tidak didukung.")
    if len(content) > 300_000:
        raise CodingError("Isi file terlalu besar (maksimal 300 KB).")
    if repo.one("SELECT id FROM projects WHERE id = ?", (project_id,)) is None:
        raise CodingError("Proyek tidak ditemukan.", 404)

    existing = repo.one(
        "SELECT id FROM code_files WHERE project_id = ? AND name = ?",
        (project_id, name),
    )
    stamp = now_iso()
    if existing:
        repo.update(
            "UPDATE code_files SET content = ?, language = ?, updated_at = ? WHERE id = ?",
            (content, language, stamp, existing["id"]),
        )
        file_id = existing["id"]
    else:
        file_id = database.new_id()
        repo.insert(
            "INSERT INTO code_files(id, project_id, name, language, content,"
            " created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
            (file_id, project_id, name[:120], language, content, stamp, stamp),
        )
    return get_file(file_id)


def delete_file(file_id: str) -> None:
    if repo.delete("DELETE FROM code_files WHERE id = ?", (file_id,)) == 0:
        raise CodingError("File tidak ditemukan.", 404)


def scan(code: str) -> dict:
    findings = []
    for line_number, line in enumerate(code.splitlines(), start=1):
        for pattern, severity, message in SECURITY_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                findings.append(
                    {
                        "line": line_number,
                        "severity": severity,
                        "message": message,
                        "snippet": line.strip()[:160],
                    }
                )
    return {
        "findings": findings,
        "summary": (
            f"{len(findings)} temuan potensial."
            if findings
            else "Tidak ada pola berisiko yang terdeteksi. Ini bukan jaminan kode aman."
        ),
    }


def explain(code: str, language: str = "python") -> str:
    if not code.strip():
        raise CodingError("Kode masih kosong.")
    if len(code) > 20_000:
        raise CodingError("Kode terlalu panjang untuk dijelaskan (maksimal 20.000 karakter).")
    messages = [
        {
            "role": "system",
            "content": (
                "Kamu mentor coding. Jelaskan kode berikut dalam Bahasa Indonesia: "
                "tujuan, alur utama, potensi bug, dan saran perbaikan. Jangan mengklaim "
                "telah menjalankan kode. Gunakan blok kode untuk contoh perbaikan."
            ),
        },
        {"role": "user", "content": f"Bahasa: {language}\n\n```{language}\n{code}\n```"},
    ]
    try:
        return provider.chat(messages)
    except AIError as error:
        raise CodingError(str(error), error.status) from error


def run_status() -> dict:
    """Eksekusi kode belum diaktifkan sampai sandbox teruji tersedia."""

    return {
        "available": False,
        "reason": (
            "Eksekusi kode dinonaktifkan: PANGID AI belum memiliki sandbox "
            "(isolasi CPU, RAM, waktu, file, dan jaringan) yang teruji. "
            "Menjalankan kode pengguna dengan subprocess biasa tidak aman."
        ),
    }
