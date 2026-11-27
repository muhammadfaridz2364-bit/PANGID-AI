"""PANGID AI — titik masuk aplikasi.

PowerShell:
    python main.py

Laptop : http://127.0.0.1:8000
HP/LAN : aktifkan di Settings > Jaringan (wajib password + persetujuan perangkat)
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.ai import provider  # noqa: E402
from app.backup import backup_manager  # noqa: E402
from app.core import config  # noqa: E402
from app.core.logsetup import setup_logging  # noqa: E402
from app.core.server import create_server, graceful_stop  # noqa: E402
from app.core.timeutil import wib_label  # noqa: E402
from app.database import database, repo  # noqa: E402
from app.security import auth  # noqa: E402
from app.system import metrics, settings_service  # noqa: E402

log = logging.getLogger("pangid.main")


def _banner(version: int, lan_enabled: bool) -> None:
    ai = provider.status(use_cache=False)
    line = "=" * 62
    print(line)
    print(f" {config.APP_NAME} // v{config.APP_VERSION}")
    print(line)
    print(f" Waktu      : {wib_label()}")
    print(f" Laptop     : http://127.0.0.1:{config.PORT}")
    if lan_enabled:
        print(f" HP / LAN   : http://{metrics.local_ip()}:{config.PORT}")
        print("              (login + persetujuan perangkat wajib)")
    else:
        print(" HP / LAN   : nonaktif (Settings > Jaringan)")
    print(f" AI         : {provider.model_label()}")
    print(f" Status AI  : {'siap' if ai.get('model_available') else 'belum siap'}")
    if provider.active() == "ollama":
        print(f" Ollama     : {'aktif' if ai.get('online') else 'tidak aktif'}")
    else:
        print(f" Gemini key : {'tersimpan' if provider.has_gemini_key() else 'belum ada'}")
    print(f" Database   : {config.DB_PATH} (skema v{version})")
    print(f" PID        : {os.getpid()}")
    print(line)
    print(" Tekan Ctrl+C untuk berhenti dengan aman.")
    print(line)


def main() -> int:
    config.ensure_dirs()
    setup_logging()

    try:
        version = database.init_db()
        repo.ensure_owner()
        if settings_service.migrate_defaults():
            log.info("Model Gemini bawaan lama dipindah ke %s.", settings_service.get("gemini_model"))
        removed = auth.cleanup_expired_sessions()
        if removed:
            log.info("%d sesi kedaluwarsa dibersihkan.", removed)
    except Exception:
        log.exception("Database gagal disiapkan.")
        print("GAGAL: database tidak dapat disiapkan. Periksa logs/pangid.log.")
        return 1

    try:
        backup_manager.auto_daily()
    except Exception:
        log.warning("Backup otomatis dilewati.", exc_info=True)
    backup_manager.start_daily_scheduler()

    lan_enabled = bool(settings_service.get("lan_enabled", 0)) and auth.password_is_set()
    host = config.resolve_host(lan_enabled)
    if settings_service.get("lan_enabled", 0) and not auth.password_is_set():
        log.warning("LAN tidak diaktifkan: password perangkat belum diatur.")

    try:
        server = create_server(host=host)
    except OSError as error:
        log.error("Gagal membuka %s:%s -> %s", host, config.PORT, error)
        print(
            f"GAGAL: port {config.PORT} tidak dapat dibuka. "
            "Hentikan proses lain atau ubah PANGID_PORT."
        )
        return 1

    log.info(
        "%s v%s berjalan di http://%s:%s (PID %s)",
        config.APP_NAME,
        config.APP_VERSION,
        host,
        config.PORT,
        os.getpid(),
    )
    _banner(version, lan_enabled)

    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\nPerintah berhenti diterima (Ctrl+C).")
    finally:
        graceful_stop(server)
        database.checkpoint()
        removed = config.clean_temp()
        log.info("Shutdown selesai; %d file sementara dibersihkan.", removed)
        print("Server dihentikan. Database, riwayat, memori, dan progres tetap tersimpan.")
        print(f"{config.APP_NAME} OFFLINE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
