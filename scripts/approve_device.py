"""Setujui atau cabut perangkat dari terminal server.

Dipakai saat PANGID AI berjalan di VPS: perangkat baru yang login lewat
internet berstatus menunggu sampai disetujui pemilik.

    python3 scripts/approve_device.py list
    python3 scripts/approve_device.py approve <device_id>
    python3 scripts/approve_device.py revoke <device_id>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import config  # noqa: E402
from app.database import database, repo  # noqa: E402
from app.security import auth  # noqa: E402


def _rows() -> list[dict]:
    return repo.rows(
        "SELECT id, name, approved, last_ip, last_seen FROM devices"
        " ORDER BY approved ASC, last_seen DESC"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Kelola perangkat PANGID AI.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="Tampilkan semua perangkat.")
    approve = sub.add_parser("approve", help="Setujui perangkat.")
    approve.add_argument("device_id")
    revoke = sub.add_parser("revoke", help="Cabut perangkat.")
    revoke.add_argument("device_id")
    args = parser.parse_args()

    config.ensure_dirs()
    database.init_db()
    repo.ensure_owner()

    if args.command == "list":
        rows = _rows()
        if not rows:
            print("Belum ada perangkat.")
            return 0
        for row in rows:
            status = "disetujui" if row["approved"] else "MENUNGGU"
            print(
                f"{row['id']}  {status:10}  {row['last_ip'] or '-':15}  "
                f"{row['last_seen'] or '-'}  {row['name']}"
            )
        return 0

    device_id = args.device_id
    target = repo.one("SELECT * FROM devices WHERE id = ?", (device_id,))
    if not target:
        print(f"Perangkat {device_id} tidak ditemukan.", file=sys.stderr)
        return 1

    if args.command == "approve":
        auth.approve_device(device_id)
        print(f"Disetujui: {target['name']} ({device_id})")
    else:
        auth.revoke_device(device_id)
        print(f"Dicabut: {target['name']} ({device_id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
