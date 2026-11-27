"""Klien Google Gemini (API key milik pengguna, opsional).

Hanya dipakai bila pengguna memilih provider Gemini dan menyimpan API key
sendiri. Semua kegagalan dilaporkan apa adanya; tidak ada fallback diam-diam
ke layanan lain.
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Iterator
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.ai.errors import AIError, AICancelled
from app.core import config

log = logging.getLogger("pangid.gemini")

_STATUS_HINTS = {
    400: "Permintaan Gemini tidak valid (periksa nama model).",
    401: "API key Gemini ditolak (401). Periksa kembali kuncinya.",
    403: "API key Gemini tidak punya izin untuk model ini (403).",
    404: (
        "Model Gemini tidak ditemukan. Model 2.5 dibatasi untuk pengguna lama; "
        "project baru pakai gemini-3.5-flash-lite atau gemini-3.8-flash."
    ),
    429: "Kuota Gemini habis atau terlalu banyak permintaan (429).",
    500: "Server Gemini sedang bermasalah (500).",
    503: "Layanan Gemini tidak tersedia (503).",
}


def _headers(api_key: str) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }


def _url(model: str, method: str = "streamGenerateContent", sse: bool = True) -> str:
    base = config.GEMINI_BASE_URL.rstrip("/")
    suffix = "?alt=sse" if sse else ""
    return f"{base}/v1beta/models/{model}:{method}{suffix}"


def _contents(messages: list[dict]) -> tuple[str, list[dict]]:
    """Pisahkan system instruction dan gabungkan peran yang berurutan."""

    system_parts: list[str] = []
    contents: list[dict] = []
    for item in messages:
        role = item.get("role")
        text = (item.get("content") or "").strip()
        if not text:
            continue
        if role == "system":
            system_parts.append(text)
            continue
        gemini_role = "model" if role == "assistant" else "user"
        if contents and contents[-1]["role"] == gemini_role:
            contents[-1]["parts"].append({"text": text})
        else:
            contents.append({"role": gemini_role, "parts": [{"text": text}]})
    if contents and contents[0]["role"] == "model":
        contents.insert(0, {"role": "user", "parts": [{"text": "(lanjutan percakapan)"}]})
    return "\n\n".join(system_parts), contents


def _payload(messages: list[dict]) -> dict:
    system, contents = _contents(messages)
    body: dict = {
        "contents": contents,
        "generationConfig": {"temperature": config.OLLAMA_TEMPERATURE},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    return body


def _error_message(error: HTTPError) -> str:
    detail = ""
    try:
        raw = error.read().decode("utf-8", "replace")
        parsed = json.loads(raw)
        detail = (parsed.get("error") or {}).get("message") or raw
    except Exception:
        detail = ""
    hint = _STATUS_HINTS.get(error.code, f"Gemini menolak permintaan (HTTP {error.code}).")
    return f"{hint} {detail[:200]}".strip()


def chat_stream(
    messages: list[dict],
    api_key: str,
    model: str | None = None,
    cancel: threading.Event | None = None,
) -> Iterator[str]:
    if not api_key:
        raise AIError(
            "API key Gemini belum disimpan. Buka Settings → AI & Model.",
            400,
            "gemini_key_missing",
        )
    model = model or config.GEMINI_MODEL
    body = json.dumps(_payload(messages), ensure_ascii=False).encode("utf-8")
    request = Request(
        _url(model), data=body, headers=_headers(api_key), method="POST"
    )
    try:
        response = urlopen(request, timeout=config.GEMINI_TIMEOUT)
    except HTTPError as error:
        raise AIError(_error_message(error), error.code, "gemini_http") from error
    except (URLError, TimeoutError, OSError) as error:
        raise AIError(
            "Tidak dapat menghubungi Gemini. Periksa koneksi internet.",
            503,
            "gemini_offline",
        ) from error

    try:
        with response:
            for raw in response:
                if cancel is not None and cancel.is_set():
                    raise AICancelled()
                line = raw.decode("utf-8", "replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                data_text = line[5:].strip()
                if not data_text or data_text == "[DONE]":
                    continue
                try:
                    data = json.loads(data_text)
                except ValueError:
                    continue
                if data.get("error"):
                    raise AIError(str(data["error"].get("message") or data["error"]))
                for candidate in data.get("candidates") or []:
                    for part in (candidate.get("content") or {}).get("parts") or []:
                        text = part.get("text") or ""
                        if text:
                            yield text
    except (URLError, TimeoutError, OSError) as error:
        raise AIError("Koneksi ke Gemini terputus.", 502, "gemini_offline") from error


def chat(messages: list[dict], api_key: str, model: str | None = None) -> str:
    return "".join(chat_stream(messages, api_key, model=model)).strip()


def list_models(api_key: str) -> list[str]:
    """Nama model yang mendukung generateContent, langsung dari Google.

    Settings memakai daftar ini, sehingga model baru muncul tanpa memperbarui
    aplikasi.
    """

    if not api_key:
        raise AIError("API key Gemini belum diisi.", 400, "gemini_key_missing")
    base = config.GEMINI_BASE_URL.rstrip("/")
    request = Request(
        f"{base}/v1beta/models?pageSize=200",
        headers={"x-goog-api-key": api_key},
        method="GET",
    )
    try:
        with urlopen(request, timeout=config.GEMINI_STATUS_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except HTTPError as error:
        raise AIError(_error_message(error), error.code, "gemini_http") from error
    except (URLError, TimeoutError, OSError) as error:
        raise AIError(
            "Tidak dapat menghubungi Gemini. Periksa koneksi internet.",
            503,
            "gemini_offline",
        ) from error
    names = []
    for item in payload.get("models") or []:
        name = str(item.get("name") or "").removeprefix("models/")
        methods = item.get("supportedGenerationMethods") or []
        if name and "generateContent" in methods:
            names.append(name)
    return sorted(names)


def check_key(api_key: str, model: str | None = None) -> dict:
    """Panggilan ringan untuk memastikan kunci dan model benar."""

    if not api_key:
        raise AIError("API key Gemini belum diisi.", 400, "gemini_key_missing")
    model = model or config.GEMINI_MODEL
    base = config.GEMINI_BASE_URL.rstrip("/")
    request = Request(
        f"{base}/v1beta/models/{model}",
        headers={"x-goog-api-key": api_key},
        method="GET",
    )
    try:
        with urlopen(request, timeout=config.GEMINI_STATUS_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except HTTPError as error:
        raise AIError(_error_message(error), error.code, "gemini_http") from error
    except (URLError, TimeoutError, OSError) as error:
        raise AIError(
            "Tidak dapat menghubungi Gemini. Periksa koneksi internet.",
            503,
            "gemini_offline",
        ) from error
    return {
        "model": payload.get("name", f"models/{model}").removeprefix("models/"),
        "display_name": payload.get("displayName") or model,
        "input_limit": payload.get("inputTokenLimit"),
    }
