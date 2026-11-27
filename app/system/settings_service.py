"""Pengaturan aplikasi dengan validasi dan nilai default."""

from __future__ import annotations

from typing import Any

from app.core import config
from app.database import repo

FONT_STYLES = ("classic", "modern", "serif")

# Semua widget yang boleh ditampilkan (dipakai untuk validasi).
WIDGETS = (
    "welcome",
    "clock",
    "ai",
    "system",
    "progress",
    "analytics",
    "continue",
    "schedule",
    "quick",
    "activity",
    "inspiration",
)

# Dashboard versi awal menampilkan semua widget. Daftar itu dipakai sebagai
# penanda "belum disesuaikan" agar pengguna mendapat tampilan ringkas baru.
LEGACY_DEFAULT_WIDGETS = list(WIDGETS)

# Model 2.5 dibatasi untuk pengguna lama. Versi sebelumnya selalu menulis
# "gemini-2.5-flash" saat menyimpan provider, jadi nilai itu dianggap bawaan
# lama, bukan pilihan sadar.
OLD_GEMINI_DEFAULT = "gemini-2.5-flash"
GEMINI_MIGRATION_KEY = "gemini_default_migrated"

# Default ringkas: hanya yang dipakai harian. Sisanya lewat "Atur widget".
DEFAULT_WIDGETS = ["welcome", "continue", "ai", "schedule", "quick"]

DEFAULTS: dict[str, Any] = {
    "theme": "matrix",
    "font_style": "classic",
    "greeting_name": "",
    "daily_goal_minutes": 60,
    "weekly_goal_minutes": 300,
    "reduced_motion": 0,
    "notifications": 1,
    "dashboard_widgets": list(DEFAULT_WIDGETS),
    "ai_provider": "ollama",
    "ollama_model": "",
    "gemini_model": config.GEMINI_MODEL,
    "lan_enabled": 0,
    "setup_done": 0,
    "onboarding_step": 0,
}

PROTECTED_PREFIXES = ("security.", "memory.paused")


def get(key: str, default: Any = None) -> Any:
    return repo.setting_get(key, DEFAULTS.get(key, default))


def get_all() -> dict[str, Any]:
    data = {key: get(key) for key in DEFAULTS}
    # Pengguna yang belum pernah mengatur widget mendapat dashboard ringkas.
    if data.get("dashboard_widgets") == LEGACY_DEFAULT_WIDGETS:
        data["dashboard_widgets"] = list(DEFAULT_WIDGETS)
    # Status kunci API hanya berupa boolean; nilainya tidak pernah dikirim.
    from app.ai import secrets_store

    data["gemini_key_set"] = secrets_store.has("gemini_api_key")
    data["gemini_key_secured"] = secrets_store.secured()
    return data


def migrate_defaults() -> bool:
    """Pindahkan penyimpanan bawaan lama ke default baru, sekali saja.

    Penanda membuat migrasi tidak berulang: kalau pengguna kemudian sengaja
    memilih model 2.5 lagi, pilihannya tidak ditimpa.
    """

    if repo.setting_get(GEMINI_MIGRATION_KEY, 0):
        return False
    migrated = repo.setting_get("gemini_model", None) == OLD_GEMINI_DEFAULT
    if migrated:
        repo.setting_set("gemini_model", DEFAULTS["gemini_model"])
    repo.setting_set(GEMINI_MIGRATION_KEY, 1)
    return migrated


def _validate(key: str, value: Any) -> Any:
    if key == "theme":
        if value not in config.THEMES:
            raise ValueError("Tema tidak valid.")
        return value
    if key == "font_style":
        if value not in FONT_STYLES:
            raise ValueError("Gaya font tidak valid.")
        return value
    if key in ("daily_goal_minutes", "weekly_goal_minutes"):
        number = int(value)
        if not 0 <= number <= 10080:
            raise ValueError("Target menit di luar batas.")
        return number
    if key in ("reduced_motion", "notifications", "lan_enabled", "setup_done"):
        return 1 if value else 0
    if key == "ai_provider":
        if value not in config.AI_PROVIDERS:
            raise ValueError("Provider AI tidak dikenal.")
        return value
    if key == "ollama_model":
        model = str(value).strip()
        if model and (
            len(model) > 80
            or any(
                char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._:-"
                for char in model
            )
        ):
            raise ValueError("Nama model Ollama tidak valid.")
        return model
    if key == "gemini_model":
        model = str(value).strip()
        if not 2 <= len(model) <= 80 or any(
            char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_"
            for char in model
        ):
            raise ValueError("Nama model Gemini tidak valid.")
        return model
    if key == "onboarding_step":
        return max(0, min(10, int(value)))
    if key == "greeting_name":
        return str(value).strip()[:60]
    if key == "dashboard_widgets":
        if not isinstance(value, list):
            raise ValueError("Daftar widget tidak valid.")
        allowed = set(WIDGETS)
        return [item for item in value if item in allowed]
    raise ValueError(f"Pengaturan {key} tidak dikenal.")


def update(values: dict[str, Any]) -> dict[str, Any]:
    changed: dict[str, Any] = {}
    for key, value in values.items():
        if key.startswith(PROTECTED_PREFIXES):
            raise ValueError("Pengaturan ini tidak dapat diubah dari endpoint umum.")
        if key not in DEFAULTS:
            continue
        changed[key] = _validate(key, value)

    if "lan_enabled" in changed and changed["lan_enabled"]:
        from app.security import auth

        if not auth.password_is_set():
            raise ValueError("Atur password perangkat sebelum mengaktifkan akses LAN.")

    for key, value in changed.items():
        repo.setting_set(key, value)

    if changed:
        repo.audit("owner", "settings.update", None, ", ".join(sorted(changed)))
    return get_all()
