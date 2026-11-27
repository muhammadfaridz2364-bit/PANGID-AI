"""Error bersama untuk semua provider AI (lokal dan online)."""

from __future__ import annotations


class AIError(Exception):
    """Kegagalan provider AI yang aman ditampilkan ke pengguna."""

    def __init__(self, message: str, status: int = 502, code: str = "ai_error"):
        super().__init__(message)
        self.status = status
        self.code = code


class AICancelled(Exception):
    """Permintaan AI dihentikan pengguna."""
