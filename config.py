"""Konfigurasi PANGID AI di root proyek.

Sumber kebenaran ada di app/core/config.py; modul ini hanya meneruskan nama
yang umum dipakai agar impor dari root tetap jelas.
"""

from app.core.config import (  # noqa: F401
    APP_NAME,
    APP_VERSION,
    BACKUPS_DIR,
    BASE_DIR,
    DATA_DIR,
    DB_PATH,
    DOCUMENTS_DIR,
    FRONTEND_DIR,
    HOST,
    INDEXES_DIR,
    LOG_DIR,
    MAX_BODY_BYTES,
    MODEL,
    OLLAMA_BASE_URL,
    PORT,
    TEMP_DIR,
    clean_temp,
    ensure_dirs,
    resolve_host,
)

__all__ = [
    "APP_NAME",
    "APP_VERSION",
    "BACKUPS_DIR",
    "BASE_DIR",
    "DATA_DIR",
    "DB_PATH",
    "DOCUMENTS_DIR",
    "FRONTEND_DIR",
    "HOST",
    "INDEXES_DIR",
    "LOG_DIR",
    "MAX_BODY_BYTES",
    "MODEL",
    "OLLAMA_BASE_URL",
    "PORT",
    "TEMP_DIR",
    "clean_temp",
    "ensure_dirs",
    "resolve_host",
]
