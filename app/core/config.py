"""Konfigurasi terpusat PANGID AI.

Semua modul membaca path, port, model, dan batas keamanan dari sini.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

APP_NAME = "PANGID AI"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = BASE_DIR / "frontend"
DATA_DIR = BASE_DIR / "data"
DOCUMENTS_DIR = DATA_DIR / "documents"
INDEXES_DIR = DATA_DIR / "indexes"
BACKUPS_DIR = DATA_DIR / "backups"
LOG_DIR = BASE_DIR / "logs"
TEMP_DIR = BASE_DIR / "temp"
DB_PATH = DATA_DIR / "pangid.db"
SECRETS_DIR = DATA_DIR / "secrets"

HOST = "127.0.0.1"
LAN_HOST = "0.0.0.0"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

DEFAULT_PORT = 8000
DEFAULT_MODEL = "qwen2.5:1.5b"
MODEL = os.environ.get("PANGID_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
OLLAMA_BASE_URL = (
    os.environ.get("PANGID_OLLAMA_URL", "http://127.0.0.1:11434").strip().rstrip("/")
    or "http://127.0.0.1:11434"
)

# Provider online opsional (Google Gemini). Tidak aktif sampai pengguna
# menyimpan API key sendiri di Settings.
GEMINI_BASE_URL = (
    os.environ.get("PANGID_GEMINI_URL", "https://generativelanguage.googleapis.com")
    .strip()
    .rstrip("/")
    or "https://generativelanguage.googleapis.com"
)
# Model 2.5 dibatasi Google untuk pengguna lama dan bisa 404 di project baru,
# jadi default memakai Flash-Lite terbaru. Bisa diganti di Settings atau lewat
# PANGID_GEMINI_MODEL.
GEMINI_MODEL = (
    os.environ.get("PANGID_GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    or "gemini-3.5-flash-lite"
)
# Saran cadangan saat daftar model live tidak tersedia (kunci belum ada atau
# Google tidak terjangkau). Hanya saran: nama lain tetap bisa diketik.
GEMINI_FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-3.8-flash")
GEMINI_TIMEOUT = 180
GEMINI_STATUS_TIMEOUT = 8
AI_PROVIDERS = ("ollama", "gemini")

THEMES = ("matrix", "dark", "light")

# Batas sumber daya dan jaringan.
OLLAMA_STATUS_TIMEOUT = 1.5
OLLAMA_CHAT_TIMEOUT = 300

# Konteks model. Default Ollama hanya 2048 token, sehingga riwayat percakapan
# lama terpotong diam-diam dan model "lupa" topik. 4096 cukup untuk 12 pesan
# terakhir tanpa membebani RAM 8 GB. Nilainya diisi di bawah lewat _int_env.
OLLAMA_TEMPERATURE = 0.4

# Batas karakter riwayat yang dikirim ulang ke model.
HISTORY_CHAR_BUDGET = 4000
MAX_JSON_BODY_BYTES = 200_000
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
MAX_CHAT_MESSAGE = 8000
SESSION_COOKIE = "pangid_session"
SESSION_DAYS = 7

# Di belakang reverse proxy (Caddy/nginx), ambil IP klien dari X-Forwarded-For
# agar perangkat remote tetap wajib login dan disetujui. Hanya aktifkan bila
# port aplikasi tidak bisa dihubungi langsung dari internet.
TRUST_PROXY = os.environ.get("PANGID_TRUST_PROXY", "").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 60

LOG_MAX_BYTES = 1_000_000
LOG_BACKUPS = 3

log = logging.getLogger("pangid.config")


def _int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw.isdigit():
        return default
    value = int(raw)
    if not minimum <= value <= maximum:
        return default
    return value


PORT = _int_env("PANGID_PORT", DEFAULT_PORT, 1, 65535)
if not os.environ.get("PANGID_PORT", "").strip():
    for env_name in ("SERVER_PORT", "PORT"):
        value = os.environ.get(env_name, "").strip()
        if value.isdigit():
            candidate = int(value)
            if 1 <= candidate <= 65535:
                PORT = candidate
                break
OLLAMA_NUM_CTX = _int_env("PANGID_NUM_CTX", 4096, 1024, 32768)


def resolve_host(lan_enabled: bool = False) -> str:
    """Alamat bind server.

    LAN hanya aktif jika diminta lewat pengaturan DAN password sudah diatur
    (diperiksa pemanggil). Default selalu loopback.
    """

    requested = (
        os.environ.get("PANGID_HOST")
        or os.environ.get("SERVER_HOST")
        or ""
    ).strip()
    if requested:
        if requested == "0.0.0.0":
            return LAN_HOST
        if requested in LOOPBACK_HOSTS:
            return HOST
        log.warning(
            "PANGID_HOST=%s diabaikan; gunakan pengaturan LAN di aplikasi.", requested
        )
        return HOST
    return LAN_HOST if lan_enabled else HOST


def ensure_dirs() -> None:
    for path in (
        DATA_DIR,
        SECRETS_DIR,
        DOCUMENTS_DIR,
        INDEXES_DIR,
        BACKUPS_DIR,
        LOG_DIR,
        TEMP_DIR,
        DB_PATH.parent,
    ):
        path.mkdir(parents=True, exist_ok=True)


def clean_temp() -> int:
    """Hapus file sementara milik PANGID AI; data pengguna tidak disentuh."""

    if not TEMP_DIR.exists():
        return 0
    removed = 0
    for item in TEMP_DIR.iterdir():
        try:
            if item.is_file() and not item.is_symlink():
                item.unlink()
                removed += 1
        except OSError:
            log.warning("File sementara tidak dapat dihapus: %s", item.name)
    return removed
