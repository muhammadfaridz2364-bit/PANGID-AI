"""Akses database SQLite PANGID AI.

Prinsip Foundation:
- satu koneksi berumur pendek per operasi (tidak menahan seluruh database di RAM);
- foreign key selalu aktif;
- WAL untuk pembacaan/penulisan yang aman;
- transaksi eksplisit untuk operasi tulis.
"""

from __future__ import annotations

import logging
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core import config
from app.database import migrations

log = logging.getLogger("pangid.database")


def new_id() -> str:
    """Identitas data berupa UUID (string)."""

    return str(uuid.uuid4())


def db_path() -> Path:
    return Path(config.DB_PATH)


def connect() -> sqlite3.Connection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path(), timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    # busy_timeout harus aktif sebelum mengubah journal_mode supaya koneksi
    # lain yang sedang menulis tidak langsung menghasilkan "database is locked".
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Transaksi tulis eksplisit; rollback otomatis saat ada error."""

    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        else:
            conn.execute("COMMIT")


def init_db() -> int:
    """Siapkan database dan terapkan migrasi; kembalikan versi skema."""

    with connection() as conn:
        version = migrations.migrate(conn)
    log.info("Database siap: %s (skema v%d)", db_path(), version)
    return version


def schema_version() -> int:
    with connection() as conn:
        return migrations.current_version(conn)


def checkpoint() -> None:
    """Gabungkan WAL ke database utama saat shutdown."""

    try:
        with connection() as conn:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.Error:
        log.warning("WAL checkpoint gagal saat shutdown.", exc_info=True)
