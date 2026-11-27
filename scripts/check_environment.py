"""Pemeriksaan lingkungan PANGID AI (Fase 0).

Jalankan dari folder proyek:

    python scripts/check_environment.py

Skrip ini hanya membaca kondisi perangkat dan layanan; tidak mengunduh model,
tidak mengubah pengaturan Windows, dan tidak menulis ke database.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

BASE_DIR = Path(__file__).resolve().parents[1]
OLLAMA_URL = os.environ.get("PANGID_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.environ.get("PANGID_MODEL", "qwen2.5:1.5b")

SYMBOLS = {"OK": "[ OK ]", "WARN": "[WARN]", "FAIL": "[FAIL]"}
results: list[tuple[str, str, str]] = []


def report(status: str, label: str, detail: str) -> None:
    results.append((status, label, detail))
    print(f"{SYMBOLS[status]} {label}: {detail}")


def ram_gb() -> float | None:
    if os.name != "nt":
        return None

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    stat = MemoryStatusEx()
    stat.dwLength = ctypes.sizeof(MemoryStatusEx)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
        return None
    return round(stat.ullTotalPhys / (1024**3), 2)


def check_python() -> None:
    version = ".".join(str(part) for part in sys.version_info[:3])
    if sys.version_info >= (3, 11):
        report("OK", "Python", f"{version} ({sys.executable})")
    else:
        report("FAIL", "Python", f"{version} terlalu lama; butuh 3.11+")

    if sys.prefix != sys.base_prefix:
        report("OK", "Virtual environment", sys.prefix)
    else:
        report("WARN", "Virtual environment", "Tidak aktif; jalankan .venv jika sudah dibuat")


def check_sqlite() -> None:
    report("OK", "SQLite", sqlite3.sqlite_version)


def check_project() -> None:
    required = [
        "main.py",
        "config.py",
        "app/core/server.py",
        "app/database/database.py",
        "frontend/index.html",
    ]
    missing = [name for name in required if not (BASE_DIR / name).is_file()]
    if missing:
        report("FAIL", "Struktur proyek", "Hilang: " + ", ".join(missing))
    else:
        report("OK", "Struktur proyek", "File inti lengkap")

    for folder in ("data", "logs", "temp", "tests"):
        path = BASE_DIR / folder
        if not path.is_dir():
            report("WARN", f"Folder {folder}", "Belum ada")
            continue
        probe = path / ".write_probe"
        try:
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            report("OK", f"Folder {folder}", "Dapat ditulis")
        except OSError:
            report("FAIL", f"Folder {folder}", "Tidak dapat ditulis")


def check_resources() -> None:
    free = shutil.disk_usage(BASE_DIR).free / (1024**3)
    if free >= 5:
        report("OK", "Ruang disk", f"{free:.2f} GB tersedia")
    else:
        report("WARN", "Ruang disk", f"Hanya {free:.2f} GB tersedia")

    total = ram_gb()
    if total is None:
        report("WARN", "RAM", "Tidak dapat dibaca pada sistem ini")
    elif total >= 7:
        report("OK", "RAM", f"{total:.2f} GB")
    else:
        report("WARN", "RAM", f"{total:.2f} GB; gunakan satu model kecil")


def check_ollama() -> None:
    try:
        with urlopen(f"{OLLAMA_URL}/api/tags", timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (URLError, TimeoutError, ValueError, OSError) as error:
        report(
            "WARN",
            "Ollama",
            f"Tidak aktif ({type(error).__name__}); jalankan Ollama sebelum memakai chat",
        )
        return

    names = [
        str(item.get("name"))
        for item in payload.get("models", [])
        if isinstance(item, dict) and item.get("name")
    ]
    report("OK", "Ollama", f"Aktif; {len(names)} model terdeteksi")

    if MODEL in names:
        report("OK", "Model lokal", MODEL)
    else:
        report("WARN", "Model lokal", f"{MODEL} belum tersedia. Model ada: {', '.join(names) or 'tidak ada'}")


def main() -> int:
    print("=" * 58)
    print(" PANGID AI // PEMERIKSAAN LINGKUNGAN")
    print("=" * 58)
    check_python()
    check_sqlite()
    check_project()
    check_resources()
    check_ollama()

    failures = [item for item in results if item[0] == "FAIL"]
    warnings = [item for item in results if item[0] == "WARN"]
    print("-" * 58)
    print(f" Ringkasan: {len(results) - len(failures) - len(warnings)} OK, "
          f"{len(warnings)} peringatan, {len(failures)} gagal")
    if failures:
        print(" Perbaiki item FAIL sebelum melanjutkan ke fase berikutnya.")
        return 1
    print(" Lingkungan siap untuk Foundation PANGID AI.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
