"""Logging PANGID AI: konsol dan file rotasi di logs/pangid.log."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from app.core import config

_configured = False


def setup_logging(level: int = logging.INFO) -> None:
    global _configured
    if _configured:
        return

    config.LOG_DIR.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setFormatter(formatter)

    log_file = config.LOG_DIR / "pangid.log"
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=config.LOG_MAX_BYTES,
        backupCount=config.LOG_BACKUPS,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(console)
    root.addHandler(file_handler)

    # HTTP request dari http.server cukup berisik; tampilkan hanya peringatan.
    logging.getLogger("pangid.http").setLevel(logging.WARNING)

    _configured = True
    logging.getLogger("pangid").info("Logging aktif: %s", log_file)
