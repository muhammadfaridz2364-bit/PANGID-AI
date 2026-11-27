"""Backup & Restore database PANGID AI.

Menggunakan API backup SQLite (aman saat database aktif), memverifikasi
integritas file backup, dan selalu membuat backup sebelum restore.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from datetime import timedelta
from pathlib import Path
from typing import Any

from app.core import config
from app.core.timeutil import now_iso, now_wib
from app.database import database, migrations, repo

log = logging.getLogger("pangid.backup")


class BackupError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _backup_dir() -> Path:
    config.BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    return config.BACKUPS_DIR


def _integrity_ok(path: Path) -> bool:
    try:
        conn = sqlite3.connect(path)
        try:
            result = conn.execute("PRAGMA integrity_check").fetchone()
            return bool(result and result[0] == "ok")
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def create_backup(label: str = "manual") -> dict:
    stamp = now_wib().strftime("%Y%m%d-%H%M%S-%f")
    target = _backup_dir() / f"pangid_{stamp}_{label[:20]}.db"
    try:
        source = sqlite3.connect(config.DB_PATH)
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()
    except sqlite3.Error as error:
        raise BackupError(f"Backup gagal: {error}") from error

    ok = _integrity_ok(target)
    record_id = database.new_id()
    repo.insert(
        "INSERT INTO backup_records(id, path, size_bytes, checksum, status, created_at)"
        " VALUES(?,?,?,?,?,?)",
        (
            record_id,
            str(target),
            target.stat().st_size,
            None,
            "terverifikasi" if ok else "rusak",
            now_iso(),
        ),
    )
    repo.audit("owner", "backup.create", record_id, label[:40])
    if not ok:
        raise BackupError("File backup dibuat tetapi gagal pemeriksaan integritas.", 500)

    return {
        "id": record_id,
        "path": str(target),
        "size_bytes": target.stat().st_size,
        "verified": True,
    }


def list_backups() -> list[dict]:
    rows = repo.rows("SELECT * FROM backup_records ORDER BY created_at DESC LIMIT 50")
    for row in rows:
        row["exists"] = Path(row["path"]).is_file()
    return rows


def restore(backup_id: str) -> dict:
    record = repo.one("SELECT * FROM backup_records WHERE id = ?", (backup_id,))
    if not record:
        raise BackupError("Backup tidak ditemukan.", 404)
    source_path = Path(record["path"])
    if not source_path.is_file():
        raise BackupError("File backup tidak ada di disk.", 404)
    if not _integrity_ok(source_path):
        raise BackupError("File backup rusak; restore dibatalkan.", 422)

    pre = create_backup("pre_restore")
    try:
        source = sqlite3.connect(source_path)
        live = sqlite3.connect(config.DB_PATH)
        try:
            source.backup(live)
        finally:
            live.close()
            source.close()
    except sqlite3.Error as error:
        raise BackupError(f"Restore gagal: {error}") from error

    with database.connection() as conn:
        version = migrations.migrate(conn)
    database.checkpoint()
    repo.audit("owner", "backup.restore", backup_id, f"pre-restore: {pre['id']}")
    return {"restored": True, "schema_version": version, "pre_restore": pre, "tested_backup": backup_id}


def auto_daily() -> dict | None:
    """Buat backup harian jika backup terakhir lebih dari 24 jam lalu."""

    last = repo.one(
        "SELECT created_at FROM backup_records WHERE status = 'terverifikasi'"
        " ORDER BY created_at DESC LIMIT 1"
    )
    if last:
        try:
            last_time = now_wib().fromisoformat(last["created_at"])
        except ValueError:
            last_time = None
        if last_time and now_wib() - last_time < timedelta(hours=24):
            return None
    try:
        return create_backup("otomatis")
    except BackupError:
        log.warning("Backup otomatis gagal.", exc_info=True)
        return None


# Aplikasi bisa menyala berbulan-bulan; backup harian tidak boleh hanya
# mengandalkan pemeriksaan saat start.
CHECK_INTERVAL_SECONDS = 3600


def run_due() -> dict | None:
    """Backup harian + retensi berkas lama; aman dipanggil berkali-kali."""

    created = auto_daily()
    if created:
        cleanup_old()
    return created


def start_daily_scheduler(
    interval: int = CHECK_INTERVAL_SECONDS,
    stop_event: threading.Event | None = None,
) -> threading.Thread:
    """Periksa backup tiap `interval` detik di thread latar."""

    stop = stop_event or threading.Event()

    def loop() -> None:
        while not stop.wait(interval):
            try:
                run_due()
            except Exception:
                log.warning("Backup harian di latar belakang gagal.", exc_info=True)

    thread = threading.Thread(target=loop, name="pangid-backup", daemon=True)
    thread.start()
    return thread


def cleanup_old(keep: int = 10) -> int:
    """Hapus file backup lama di luar catatan terbaru (hanya file di folder backup)."""

    rows = repo.rows("SELECT * FROM backup_records ORDER BY created_at DESC")
    removed = 0
    for record in rows[keep:]:
        path = Path(record["path"])
        try:
            path.resolve().relative_to(_backup_dir().resolve())
        except (ValueError, OSError):
            continue
        try:
            path.unlink(missing_ok=True)
            removed += 1
        except OSError:
            continue
    return removed
