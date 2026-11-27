"""Keamanan PANGID AI: password, perangkat, sesi, dan audit.

Kebijakan:
- Password disimpan sebagai hash PBKDF2-SHA256, bukan teks biasa.
- Perangkat utama (loopback) dipercaya; perangkat LAN harus login dan
  disetujui pemilik sebelum mendapat sesi.
- Sesi berupa token acak; yang disimpan di database hanya hash SHA-256.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import threading
import time
from datetime import timedelta
from typing import Any

from app.core import config
from app.core.timeutil import now_iso, now_wib
from app.database import database, repo

PBKDF2_ITERATIONS = 200_000
PASSWORD_KEY = "security.password_hash"

_login_hits: dict[str, list[float]] = {}
_login_lock = threading.Lock()


class AuthError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise AuthError("Password minimal 8 karakter.")
    if len(password) > 200:
        raise AuthError("Password terlalu panjang.")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(iterations)
        )
        return hmac.compare_digest(expected, actual)
    except (ValueError, TypeError):
        return False


def password_is_set() -> bool:
    return bool(repo.setting_get(PASSWORD_KEY))


def set_password(password: str, current: str | None = None) -> None:
    stored = repo.setting_get(PASSWORD_KEY)
    if stored and not verify_password(current or "", stored):
        raise AuthError("Password saat ini salah.", 403)
    repo.setting_set(PASSWORD_KEY, hash_password(password))
    repo.audit("owner", "password.set", "security", "Password perangkat diperbarui.")


def remove_password(current: str) -> None:
    stored = repo.setting_get(PASSWORD_KEY)
    if not stored:
        return
    if not verify_password(current, stored):
        raise AuthError("Password saat ini salah.", 403)
    repo.setting_delete(PASSWORD_KEY)
    with database.transaction() as conn:
        conn.execute("DELETE FROM sessions")
    repo.audit("owner", "password.remove", "security", "Password dihapus; sesi dicabut.")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _fingerprint(ip: str, user_agent: str) -> str:
    return hashlib.sha256(f"{ip}|{user_agent[:200]}".encode("utf-8")).hexdigest()


def get_or_create_device(ip: str, user_agent: str, name: str | None = None) -> dict[str, Any]:
    fingerprint = _fingerprint(ip, user_agent)
    existing = repo.one("SELECT * FROM devices WHERE fingerprint = ?", (fingerprint,))
    stamp = now_iso()
    if existing:
        repo.update(
            "UPDATE devices SET last_seen = ?, last_ip = ? WHERE id = ?",
            (stamp, ip, existing["id"]),
        )
        existing["last_seen"] = stamp
        return existing

    device_id = database.new_id()
    label = (name or "").strip() or f"Perangkat {ip}"
    repo.insert(
        "INSERT INTO devices(id, name, fingerprint, approved, last_ip, user_agent,"
        " created_at, last_seen) VALUES(?,?,?,?,?,?,?,?)",
        (device_id, label[:80], fingerprint, 0, ip, user_agent[:300], stamp, stamp),
    )
    repo.audit("system", "device.new", device_id, f"Perangkat baru {label[:80]} dari {ip}")
    return repo.one("SELECT * FROM devices WHERE id = ?", (device_id,))  # type: ignore[return-value]


def approve_device(device_id: str) -> None:
    repo.update("UPDATE devices SET approved = 1, last_seen = ? WHERE id = ?", (now_iso(), device_id))
    repo.audit("owner", "device.approve", device_id, "Perangkat disetujui.")


def revoke_device(device_id: str) -> None:
    repo.update("UPDATE devices SET approved = 0 WHERE id = ?", (device_id,))
    with database.transaction() as conn:
        conn.execute("DELETE FROM sessions WHERE device_id = ?", (device_id,))
    repo.audit("owner", "device.revoke", device_id, "Perangkat dicabut.")


def create_session(user_id: str, device_id: str | None, ip: str) -> str:
    token = secrets.token_urlsafe(32)
    now = now_wib()
    expires = now + timedelta(days=config.SESSION_DAYS)
    repo.insert(
        "INSERT INTO sessions(id, user_id, device_id, token_hash, created_at,"
        " expires_at, last_seen) VALUES(?,?,?,?,?,?,?)",
        (
            database.new_id(),
            user_id,
            device_id,
            _token_hash(token),
            now.isoformat(timespec="seconds"),
            expires.isoformat(timespec="seconds"),
            now.isoformat(timespec="seconds"),
        ),
    )
    return token


def session_identity(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    row = repo.one(
        "SELECT s.*, d.approved AS device_approved FROM sessions s"
        " LEFT JOIN devices d ON d.id = s.device_id WHERE s.token_hash = ?",
        (_token_hash(token),),
    )
    if not row:
        return None
    if row["expires_at"] < now_iso():
        repo.delete("DELETE FROM sessions WHERE id = ?", (row["id"],))
        return None
    if row["device_id"] and not row["device_approved"]:
        return None
    repo.update("UPDATE sessions SET last_seen = ? WHERE id = ?", (now_iso(), row["id"]))
    return {"user_id": row["user_id"], "device_id": row["device_id"], "session_id": row["id"]}


def revoke_session(token: str) -> None:
    repo.delete("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


def revoke_other_sessions(keep_token: str | None) -> None:
    if keep_token:
        repo.delete(
            "DELETE FROM sessions WHERE token_hash != ?",
            (_token_hash(keep_token),),
        )
    else:
        repo.delete("DELETE FROM sessions")


def login_rate_limited(ip: str) -> bool:
    now = time.time()
    with _login_lock:
        recent = [t for t in _login_hits.get(ip, []) if now - t < config.LOGIN_WINDOW_SECONDS]
        if len(recent) >= config.LOGIN_ATTEMPTS:
            _login_hits[ip] = recent
            return True
        recent.append(now)
        _login_hits[ip] = recent
    return False


def login(password: str, ip: str, user_agent: str, device_name: str | None = None) -> dict[str, Any]:
    if not password_is_set():
        raise AuthError("Password belum diatur. Atur melalui Settings di perangkat utama.", 409)
    if login_rate_limited(ip):
        raise AuthError("Terlalu banyak percobaan login. Coba lagi sebentar.", 429)

    stored = repo.setting_get(PASSWORD_KEY)
    if not verify_password(password, stored):
        repo.audit("system", "auth.failed", None, f"Login gagal dari {ip}")
        raise AuthError("Password salah.", 401)

    owner_id = repo.ensure_owner()
    device = get_or_create_device(ip, user_agent, device_name)
    remote = ip not in config.LOOPBACK_HOSTS
    if remote and not device["approved"]:
        repo.audit("system", "auth.pending", device["id"], f"Menunggu persetujuan dari {ip}")
        raise AuthError(
            "Perangkat ini menunggu persetujuan pemilik di Settings > Keamanan.", 403
        )

    if not remote:
        approve_device(device["id"])

    token = create_session(owner_id, device["id"], ip)
    repo.audit("owner", "auth.login", device["id"], f"Login berhasil dari {ip}")
    return {"token": token, "device": device, "remote": remote}


def list_devices() -> list[dict[str, Any]]:
    return repo.rows("SELECT * FROM devices ORDER BY last_seen DESC")


def list_sessions() -> list[dict[str, Any]]:
    return repo.rows(
        "SELECT s.id, s.created_at, s.expires_at, s.last_seen, s.device_id,"
        " d.name AS device_name FROM sessions s LEFT JOIN devices d ON d.id = s.device_id"
        " ORDER BY s.last_seen DESC"
    )


def cleanup_expired_sessions() -> int:
    return repo.delete("DELETE FROM sessions WHERE expires_at < ?", (now_iso(),))
