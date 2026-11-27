"""Pulihkan database PANGID AI dari berkas backup tanpa menjalankan server.

    python3 scripts/restore.py list
    python3 scripts/restore.py verify data/backups/pangid_....db
    python3 scripts/restore.py restore data/backups/pangid_....db

Restore memakai API backup SQLite, jadi aman dijalankan meski database sedang
dipakai. Sebelum menimpa, database saat ini disalin ke
data/backups/pre_restore_<waktu>.db. Versi skema hasil restore dicetak;
migrasi ke versi yang lebih baru berjalan otomatis saat aplikasi start.

Hanya memakai pustaka standar, sehingga tetap bisa dipakai saat aplikasi
tidak bisa dijalankan.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = ROOT / "data"


class RestoreError(Exception):
    pass


def _db_path(data_dir: Path) -> Path:
    return data_dir / "pangid.db"


def _backups_dir(data_dir: Path) -> Path:
    return data_dir / "backups"


def _copy(source: Path, target: Path) -> None:
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)


def integrity_ok(path: Path) -> bool:
    try:
        with closing(sqlite3.connect(path)) as conn:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            return bool(row and row[0] == "ok")
    except sqlite3.Error:
        return False


def table_counts(path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    with closing(sqlite3.connect(path)) as conn:
        names = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
                " AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        for name in names:
            counts[name] = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
    return counts


def schema_version(path: Path) -> int:
    with closing(sqlite3.connect(path)) as conn:
        row = conn.execute("PRAGMA user_version").fetchone()
    return int(row[0]) if row else 0


def restore(source: Path, data_dir: Path) -> dict:
    if not source.is_file():
        raise RestoreError(f"Berkas backup tidak ditemukan: {source}")
    if not integrity_ok(source):
        raise RestoreError("Berkas backup rusak: integrity_check gagal.")
    target = _db_path(data_dir)
    if not target.is_file():
        raise RestoreError(f"Database tujuan tidak ada: {target}")

    backups = _backups_dir(data_dir)
    backups.mkdir(parents=True, exist_ok=True)
    snapshot = backups / f"pre_restore_{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
    _copy(target, snapshot)
    _copy(source, target)
    return {
        "snapshot": snapshot,
        "schema_version": schema_version(target),
        "tables": table_counts(target),
    }


def _print_counts(counts: dict[str, int]) -> None:
    for name, count in counts.items():
        print(f"  {name:<20} {count}")


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--data-dir",
        default=str(DEFAULT_DATA_DIR),
        help="Folder data aplikasi (default: data/ di samping proyek).",
    )
    parser = argparse.ArgumentParser(description="Backup dan restore PANGID AI.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", parents=[common], help="Tampilkan berkas backup.")
    verify = sub.add_parser(
        "verify", parents=[common], help="Periksa integritas satu berkas backup."
    )
    verify.add_argument("path")
    restore_cmd = sub.add_parser(
        "restore", parents=[common], help="Pulihkan database dari berkas backup."
    )
    restore_cmd.add_argument("path")
    args = parser.parse_args()

    data_dir = Path(args.data_dir).expanduser()

    if args.command == "list":
        backups = sorted(_backups_dir(data_dir).glob("*.db"), reverse=True)
        if not backups:
            print(f"Belum ada backup di {_backups_dir(data_dir)}.")
            return 0
        for path in backups:
            size = path.stat().st_size / (1024 * 1024)
            print(f"{path.name}  {size:6.1f} MB  {'ok' if integrity_ok(path) else 'RUSAK'}")
        return 0

    path = Path(args.path).expanduser()
    if not path.is_file():
        print(f"Berkas tidak ditemukan: {path}", file=sys.stderr)
        return 2

    if args.command == "verify":
        if not integrity_ok(path):
            print(f"{path.name}: RUSAK", file=sys.stderr)
            return 1
        print(f"{path.name}: ok (skema v{schema_version(path)})")
        _print_counts(table_counts(path))
        return 0

    try:
        result = restore(path, data_dir)
    except RestoreError as error:
        print(f"Restore dibatalkan: {error}", file=sys.stderr)
        return 2
    print(f"Dipulihkan dari {path.name}")
    print(f"  salinan sebelum restore: {result['snapshot']}")
    print(f"  skema v{result['schema_version']}")
    _print_counts(result["tables"])
    print("Jalankan ulang aplikasi; migrasi skema berjalan otomatis saat start.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
