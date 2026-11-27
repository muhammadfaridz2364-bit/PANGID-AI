"""Pemilihan provider AI: Ollama lokal (default) atau Google Gemini.

Baris tunggal yang dipakai seluruh aplikasi. Tidak ada fallback otomatis:
jika pengguna memilih Gemini dan kuncinya belum ada, permintaan gagal dengan
pesan yang jelas, bukan diam-diam pindah ke layanan lain.
"""

from __future__ import annotations

import logging
import threading
from typing import Iterator

from app.ai import gemini_client, ollama_client, secrets_store
from app.ai.errors import AIError
from app.core import config
from app.system import settings_service

log = logging.getLogger("pangid.provider")

GEMINI_SECRET = "gemini_api_key"


def active() -> str:
    provider = settings_service.get("ai_provider", "ollama")
    return provider if provider in config.AI_PROVIDERS else "ollama"


def gemini_model() -> str:
    model = settings_service.get("gemini_model", config.GEMINI_MODEL)
    return model if isinstance(model, str) and model.strip() else config.GEMINI_MODEL


def ollama_model() -> str:
    """Model Ollama pilihan pengguna; kosong berarti default proyek."""

    model = settings_service.get("ollama_model", "")
    return model.strip() if isinstance(model, str) and model.strip() else config.MODEL


def model_label() -> str:
    if active() == "gemini":
        return f"{gemini_model()} (Gemini)"
    return f"{ollama_model()} (Ollama)"


def has_gemini_key() -> bool:
    return secrets_store.has(GEMINI_SECRET)


def set_gemini_key(key: str) -> None:
    secrets_store.set_secret(GEMINI_SECRET, key)


def clear_gemini_key() -> bool:
    return secrets_store.delete_secret(GEMINI_SECRET)


def gemini_key_preview() -> str:
    return secrets_store.masked(GEMINI_SECRET)


def status(use_cache: bool = True) -> dict:
    """Bentuk data seragam untuk dashboard, /api/status, dan Settings."""

    if active() == "gemini":
        key_ready = has_gemini_key()
        return {
            "provider": "gemini",
            "online": key_ready,
            "models": [gemini_model()],
            "model_available": key_ready,
            "secured": secrets_store.secured(),
            "key_set": key_ready,
        }
    info = dict(ollama_client.models(use_cache=use_cache, model=ollama_model()))
    info["provider"] = "ollama"
    info["key_set"] = False
    return info


def _gemini_key() -> str:
    key = secrets_store.get_secret(GEMINI_SECRET)
    if not key:
        raise AIError(
            "API key Gemini belum disimpan. Buka Settings → AI & Model.",
            400,
            "gemini_key_missing",
        )
    return key


def chat(messages: list[dict], model: str | None = None) -> str:
    if active() == "gemini":
        return gemini_client.chat(messages, _gemini_key(), model=model or gemini_model())
    return ollama_client.chat(messages, model=model or ollama_model())


def chat_stream(
    messages: list[dict],
    model: str | None = None,
    cancel: threading.Event | None = None,
) -> Iterator[str]:
    if active() == "gemini":
        return gemini_client.chat_stream(
            messages, _gemini_key(), model=model or gemini_model(), cancel=cancel
        )
    return ollama_client.chat_stream(messages, model=model or ollama_model(), cancel=cancel)


def list_gemini_models() -> list[str]:
    """Model Gemini terbaru dari Google, memakai kunci yang tersimpan."""

    return gemini_client.list_models(_gemini_key())


def test_gemini(key: str | None = None, model: str | None = None) -> dict:
    """Uji kunci yang diberikan (belum disimpan) atau kunci tersimpan."""

    api_key = (key or "").strip() or _gemini_key()
    return gemini_client.check_key(api_key, model=model or gemini_model())
