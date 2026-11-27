"""Metrik sistem nyata: RAM, disk, uptime, dan alamat LAN."""

from __future__ import annotations

import ctypes
import os
import shutil
import socket
import threading
import time
from pathlib import Path

from app.core import config

_started = time.time()
_active: dict[str, threading.Event] = {}
_active_lock = threading.Lock()


class MemoryStatus(ctypes.Structure):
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


def ram() -> dict:
    if os.name != "nt":
        return {"available": False}
    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return {"available": False}
    total = status.ullTotalPhys / (1024**3)
    free = status.ullAvailPhys / (1024**3)
    return {
        "available": True,
        "total_gb": round(total, 2),
        "free_gb": round(free, 2),
        "used_gb": round(total - free, 2),
        "percent": int(status.dwMemoryLoad),
    }


def disk() -> dict:
    usage = shutil.disk_usage(Path(config.BASE_DIR))
    return {
        "total_gb": round(usage.total / (1024**3), 2),
        "free_gb": round(usage.free / (1024**3), 2),
    }


def uptime_seconds() -> int:
    return int(time.time() - _started)


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"


def register_active(request_id: str) -> threading.Event:
    event = threading.Event()
    with _active_lock:
        _active[request_id] = event
    return event


def cancel_active(request_id: str) -> bool:
    with _active_lock:
        event = _active.get(request_id)
    if event:
        event.set()
        return True
    return False


def finish_active(request_id: str) -> None:
    with _active_lock:
        _active.pop(request_id, None)


def cancel_all() -> int:
    with _active_lock:
        events = list(_active.values())
    for event in events:
        event.set()
    return len(events)


def active_count() -> int:
    with _active_lock:
        return len(_active)


def snapshot() -> dict:
    return {
        "ram": ram(),
        "disk": disk(),
        "uptime_seconds": uptime_seconds(),
        "active_generations": active_count(),
        "local_ip": local_ip(),
        "pid": os.getpid(),
        "python": os.sys.version.split()[0],
    }
