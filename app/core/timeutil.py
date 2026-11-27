"""Helper waktu PANGID AI.

Zona waktu utama aplikasi adalah Asia/Jakarta (WIB, UTC+7) dan format waktu
yang dipakai adalah 24 jam.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7), "WIB")


def now_wib() -> datetime:
    return datetime.now(WIB)


def now_iso() -> str:
    """Timestamp ISO-8601 lengkap dengan offset, mis. 2026-11-26T02:30:00+07:00."""

    return now_wib().isoformat(timespec="seconds")


def wib_label() -> str:
    """Jam WIB format 24 jam, mis. 02:30:00 WIB."""

    return now_wib().strftime("%H:%M:%S WIB")


def date_stamp() -> str:
    """Stempel waktu aman untuk nama file, mis. 20261126-023000."""

    return now_wib().strftime("%Y%m%d-%H%M%S")
