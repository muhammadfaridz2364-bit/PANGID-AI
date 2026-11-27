"""Migrasi skema database PANGID AI.

Versi skema disimpan di PRAGMA user_version. Sebelum database yang sudah
berisi diterapkan migrasi baru, salinan dibuat dengan API backup SQLite
(bukan menyalin file database yang sedang aktif) ke data/backups.

Foundation 0.2 juga harus mampu membuka database prototipe lama yang tabel
`messages`-nya belum memiliki `conversation_id`. Data lama tidak dihapus:
tabelnya diarsipkan lalu isinya diimpor ke percakapan baru.
"""

from __future__ import annotations

import logging
import sqlite3
import uuid

from app.core import config
from app.core.timeutil import now_iso, now_wib
from app.database.schema import SCHEMA_V1, SCHEMA_V2

log = logging.getLogger("pangid.database")

MIGRATIONS: list[tuple[int, str]] = [
    (1, SCHEMA_V1),
    (2, SCHEMA_V2),
]

LEGACY_ARCHIVE = "legacy_messages_archive"
LEGACY_IMPORTED = "legacy_messages_imported"


def current_version(conn: sqlite3.Connection) -> int:
    row = conn.execute("PRAGMA user_version").fetchone()
    return int(row[0]) if row else 0


def _table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")]


def _backup_before_migration(
    conn: sqlite3.Connection, target_version: int
) -> None:
    """Backup hanya jika database sudah memiliki skema/data sebelumnya."""

    if current_version(conn) == 0:
        return

    config.BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = now_wib().strftime("%Y%m%d-%H%M%S-%f")
    path = config.BACKUPS_DIR / f"pre_migration_v{target_version}_{stamp}.db"

    destination = sqlite3.connect(path)
    try:
        conn.backup(destination)
    finally:
        # Harus ditutup eksplisit: context manager sqlite3 hanya commit,
        # sehingga di Windows file backup tetap terkunci.
        destination.close()
    log.info("Backup sebelum migrasi dibuat: %s", path)


def _apply_schema(conn: sqlite3.Connection, version: int, sql: str) -> None:
    script = "BEGIN;\n" + sql.strip() + "\nCOMMIT;"
    try:
        conn.executescript(script)
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        log.exception("Migrasi database v%d gagal.", version)
        raise


def _archive_legacy_messages(conn: sqlite3.Connection) -> None:
    """Ganti nama tabel messages lama agar skema baru bisa dibuat."""

    columns = _table_columns(conn, "messages")
    if not columns or "conversation_id" in columns:
        return

    target = LEGACY_ARCHIVE
    counter = 2
    while _table_columns(conn, target):
        target = f"{LEGACY_ARCHIVE}_{counter}"
        counter += 1

    conn.execute(f"ALTER TABLE messages RENAME TO {target}")
    log.warning("Tabel messages versi lama diarsipkan sebagai %s.", target)


def _import_legacy_messages(conn: sqlite3.Connection) -> None:
    """Pindahkan isi arsip lama ke percakapan baru, sekali saja."""

    columns = _table_columns(conn, LEGACY_ARCHIVE)
    if not columns:
        return

    rows = conn.execute(f"SELECT * FROM {LEGACY_ARCHIVE} ORDER BY rowid").fetchall()
    stamp = now_iso()

    conn.execute("BEGIN IMMEDIATE")
    try:
        if rows:
            groups: dict[str, list[sqlite3.Row]] = {}
            for row in rows:
                mode = str(row["mode"]).strip() if "mode" in columns else "chat"
                groups.setdefault(mode or "chat", []).append(row)

            for mode, items in groups.items():
                conversation_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO conversations"
                    "(id, user_id, mode, title, created_at, updated_at)"
                    " VALUES(?,?,?,?,?,?)",
                    (
                        conversation_id,
                        None,
                        mode,
                        f"Arsip percakapan {mode}",
                        stamp,
                        stamp,
                    ),
                )
                for row in items:
                    role = str(row["role"]) if "role" in columns else "user"
                    if role not in {"system", "user", "assistant"}:
                        role = "user"
                    content = str(row["content"]) if "content" in columns else ""
                    created = (
                        str(row["created_at"]) if "created_at" in columns else stamp
                    ) or stamp
                    conn.execute(
                        "INSERT INTO messages"
                        "(id, conversation_id, role, content, created_at)"
                        " VALUES(?,?,?,?,?)",
                        (
                            str(uuid.uuid4()),
                            conversation_id,
                            role,
                            content,
                            created,
                        ),
                    )
            log.info("%d pesan lama diimpor ke percakapan arsip.", len(rows))

        conn.execute(f"ALTER TABLE {LEGACY_ARCHIVE} RENAME TO {LEGACY_IMPORTED}")
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        log.exception("Impor pesan lama gagal; arsip tetap utuh.")
        raise


def migrate(conn: sqlite3.Connection) -> int:
    """Terapkan migrasi yang belum ada, lalu kembalikan versi skema."""

    for version, sql in MIGRATIONS:
        if current_version(conn) >= version:
            continue

        _backup_before_migration(conn, version)

        if version == 1:
            _archive_legacy_messages(conn)

        _apply_schema(conn, version, sql)

        if version == 1:
            _import_legacy_messages(conn)

        conn.execute(f"PRAGMA user_version = {version}")
        log.info("Migrasi database v%d diterapkan.", version)

    return current_version(conn)
