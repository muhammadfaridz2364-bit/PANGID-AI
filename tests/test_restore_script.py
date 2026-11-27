"""Tes perintah restore yang dipakai saat aplikasi tidak bisa dijalankan.

Tes ini menjalankan scripts/restore.py sebagai proses terpisah pada database
SQLite kecil, sehingga benar-benar menguji perintah yang akan dipakai di VM.
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "restore.py"


class RestoreScriptTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / "data"
        (self.data / "backups").mkdir(parents=True)
        self.db = self.data / "pangid.db"
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
            conn.execute("INSERT INTO notes (body) VALUES ('isi sebelum backup')")
            conn.commit()
        self.backup = self.data / "backups" / "pangid_uji.db"
        self._copy(self.db, self.backup)
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("DELETE FROM notes")
            conn.commit()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    @staticmethod
    def _copy(source: Path, target: Path) -> None:
        with closing(sqlite3.connect(source)) as src, closing(
            sqlite3.connect(target)
        ) as dst:
            src.backup(dst)

    def _notes(self) -> list[str]:
        with closing(sqlite3.connect(self.db)) as conn:
            return [row[0] for row in conn.execute("SELECT body FROM notes")]

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
            timeout=60,
        )

    def test_verify_lists_tables(self) -> None:
        result = self._run("verify", str(self.backup))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("notes", result.stdout)

    def test_restore_returns_data_and_snapshots_current_db(self) -> None:
        self.assertEqual(self._notes(), [])
        result = self._run("restore", str(self.backup), "--data-dir", str(self.data))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Dipulihkan", result.stdout)
        self.assertEqual(self._notes(), ["isi sebelum backup"])

        snapshots = list((self.data / "backups").glob("pre_restore_*.db"))
        self.assertEqual(len(snapshots), 1, "database saat ini harus disalin dulu")
        with closing(sqlite3.connect(snapshots[0])) as conn:
            empty = conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        self.assertEqual(empty, 0, "salinan harus berisi data sebelum restore")

    def test_restore_refuses_broken_file(self) -> None:
        broken = self.data / "backups" / "rusak.db"
        broken.write_bytes(b"bukan database sqlite")
        self.assertEqual(self._run("verify", str(broken)).returncode, 1)
        result = self._run("restore", str(broken), "--data-dir", str(self.data))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self._notes(), [], "data tidak boleh tersentuh")

    def test_restore_missing_file(self) -> None:
        missing = self.data / "backups" / "tidak-ada.db"
        self.assertEqual(
            self._run("restore", str(missing), "--data-dir", str(self.data)).returncode,
            2,
        )
