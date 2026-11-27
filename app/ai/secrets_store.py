"""Penyimpanan rahasia lokal untuk API key.

Di Windows kunci dienkripsi dengan DPAPI (`CryptProtectData`), sehingga hanya
akun Windows pemilik aplikasi yang dapat membukanya. Kunci tidak pernah masuk
database, tidak pernah dikirim ke browser, dan tidak pernah ditulis ke log.

Jika DPAPI tidak tersedia (bukan Windows), kunci disimpan sebagai file dengan
izin 0600 dan status "tanpa enkripsi" dilaporkan apa adanya.
"""

from __future__ import annotations

import ctypes
import logging
import os
from pathlib import Path

from app.core import config

log = logging.getLogger("pangid.secrets")

def _secrets_dir() -> Path:
    """Dibaca saat dipakai agar tes dapat memakai folder sementara."""

    return Path(getattr(config, "SECRETS_DIR", config.DATA_DIR / "secrets"))


class SecretError(Exception):
    def __init__(self, message: str, status: int = 500):
        super().__init__(message)
        self.status = status


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.c_uint32),  # DWORD; c_uint32 agar modul bisa diimpor di Linux
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _to_blob(data: bytes) -> _DataBlob:
    buffer = ctypes.create_string_buffer(data, len(data))
    return _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))


def _from_blob(blob: _DataBlob) -> bytes:
    return ctypes.string_at(blob.pbData, blob.cbData)


def _dpapi_available() -> bool:
    return os.name == "nt"


def _protect(data: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    blob_in = _to_blob(data)
    blob_out = _DataBlob()
    ok = crypt32.CryptProtectData(
        ctypes.byref(blob_in), "PANGID AI secret", None, None, None, 0,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise SecretError("Windows gagal mengenkripsi kunci API.")
    try:
        return _from_blob(blob_out)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _unprotect(data: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    blob_in = _to_blob(data)
    blob_out = _DataBlob()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    )
    if not ok:
        raise SecretError("Kunci API tidak dapat dibuka oleh akun Windows ini.")
    try:
        return _from_blob(blob_out)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _paths(name: str) -> tuple[Path, Path]:
    base = _secrets_dir()
    return base / f"{name}.bin", base / f"{name}.raw"


def secured() -> bool:
    """True bila enkripsi sistem tersedia untuk kunci yang disimpan."""

    return _dpapi_available()


def has(name: str) -> bool:
    protected, raw = _paths(name)
    return protected.exists() or raw.exists()


def set_secret(name: str, value: str) -> None:
    value = (value or "").strip()
    if not value:
        raise SecretError("Kunci API tidak boleh kosong.", 422)
    _secrets_dir().mkdir(parents=True, exist_ok=True)
    protected, raw = _paths(name)
    if _dpapi_available():
        protected.write_bytes(_protect(value.encode("utf-8")))
        raw.unlink(missing_ok=True)
    else:
        raw.write_bytes(value.encode("utf-8"))
        try:
            os.chmod(raw, 0o600)
        except OSError:  # pragma: no cover - platform lain
            log.warning("Izin file rahasia tidak dapat diatur.")
        protected.unlink(missing_ok=True)
    log.info("Rahasia %s disimpan (enkripsi sistem: %s).", name, _dpapi_available())


def get_secret(name: str) -> str | None:
    protected, raw = _paths(name)
    try:
        if protected.exists():
            return _unprotect(protected.read_bytes()).decode("utf-8")
        if raw.exists():
            return raw.read_text(encoding="utf-8")
    except (OSError, SecretError) as error:
        log.warning("Rahasia %s tidak dapat dibaca: %s", name, type(error).__name__)
        return None
    return None


def delete_secret(name: str) -> bool:
    removed = False
    for path in _paths(name):
        if path.exists():
            path.unlink(missing_ok=True)
            removed = True
    return removed


def masked(name: str) -> str:
    """Pratinjau aman untuk UI: hanya 4 karakter terakhir."""

    value = get_secret(name)
    if not value:
        return ""
    return "•" * 8 + value[-4:]
