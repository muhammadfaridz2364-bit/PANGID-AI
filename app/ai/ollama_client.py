"""Klien Ollama (AI lokal).

Tidak ada pemanggilan provider online pada versi ini. Semua jawaban berasal
dari Ollama di localhost, dan semua kegagalan dilaporkan apa adanya.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Iterator

from app.core import config
from app.ai.errors import AIError, AICancelled
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

log = logging.getLogger("pangid.ollama")

_status_cache: tuple[float, dict] | None = None
_status_lock = threading.Lock()


class OllamaError(AIError):
    """Kegagalan Ollama yang aman ditampilkan ke pengguna."""

    def __init__(self, message: str, status: int = 502, code: str = "ollama_error"):
        super().__init__(message, status, code)


class OllamaCancelled(AICancelled):
    """Permintaan dihentikan pengguna."""


def _post(path: str, payload: dict, timeout: float):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(
        config.OLLAMA_BASE_URL + path,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    return urlopen(request, timeout=timeout)


def models(use_cache: bool = True, model: str | None = None) -> dict:
    global _status_cache
    now = time.time()
    with _status_lock:
        if use_cache and _status_cache and now - _status_cache[0] < 3.0:
            return _status_cache[1]

    try:
        with urlopen(
            config.OLLAMA_BASE_URL + "/api/tags",
            timeout=config.OLLAMA_STATUS_TIMEOUT,
        ) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (URLError, HTTPError, TimeoutError, ValueError, OSError) as error:
        result = {
            "online": False,
            "models": [],
            "model_available": False,
            "error": type(error).__name__,
        }
    else:
        names = [
            str(item.get("name"))
            for item in payload.get("models", [])
            if isinstance(item, dict) and item.get("name")
        ]
        result = {
            "online": True,
            "models": names,
            "model_available": (model or config.MODEL) in names,
        }

    with _status_lock:
        _status_cache = (now, result)
    return result


def chat(messages: list[dict], model: str | None = None) -> str:
    """Jawaban non-streaming (dipakai untuk ringkasan/quiz)."""

    chunks = list(chat_stream(messages, model=model))
    return "".join(chunks).strip()


def chat_stream(
    messages: list[dict],
    model: str | None = None,
    cancel: threading.Event | None = None,
) -> Iterator[str]:
    """Stream potongan teks dari Ollama; memeriksa cancel di setiap baris."""

    payload = {
        "model": model or config.MODEL,
        "messages": messages,
        "stream": True,
        "options": {
            "temperature": config.OLLAMA_TEMPERATURE,
            "num_ctx": config.OLLAMA_NUM_CTX,
        },
    }
    try:
        response = _post("/api/chat", payload, config.OLLAMA_CHAT_TIMEOUT)
    except HTTPError as error:
        detail = ""
        try:
            detail = error.read().decode("utf-8", "replace")
        except Exception:
            pass
        if error.code == 404:
            raise OllamaError(
                f"Model {payload['model']} tidak ditemukan di Ollama.", 503, "model_missing"
            ) from error
        raise OllamaError(f"Ollama menolak permintaan (HTTP {error.code}). {detail[:200]}") from error
    except (URLError, TimeoutError, OSError) as error:
        raise OllamaError(
            "Ollama tidak aktif. Jalankan Ollama lalu coba lagi.", 503, "ollama_offline"
        ) from error

    try:
        with response:
            for raw in response:
                if cancel is not None and cancel.is_set():
                    raise OllamaCancelled()
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                if isinstance(data, dict) and data.get("error"):
                    raise OllamaError(str(data["error"]), 502, "ollama_error")
                message = data.get("message") or {}
                content = message.get("content") or ""
                if content:
                    yield content
                if data.get("done"):
                    break
    except (URLError, TimeoutError, OSError) as error:
        raise OllamaError("Koneksi ke Ollama terputus.", 502, "ollama_offline") from error


def unload_model(model: str | None = None) -> dict:
    """Minta Ollama melepas model aktif dari RAM (hanya model PANGID)."""

    target = model or config.MODEL
    try:
        response = _post(
            "/api/chat",
            {"model": target, "messages": [], "keep_alive": 0, "stream": False},
            15,
        )
        with response:
            response.read()
        log.info("Model %s diminta dilepas dari RAM.", target)
        return {"model": target, "unloaded": True}
    except (URLError, HTTPError, TimeoutError, OSError) as error:
        raise OllamaError(f"Gagal melepas model: {type(error).__name__}") from error
