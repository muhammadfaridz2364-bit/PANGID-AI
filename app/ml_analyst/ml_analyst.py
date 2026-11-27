"""Mobile Legends Analyst.

PANGID AI tidak memiliki koneksi ke API statistik Moonton. Basis pengetahuan
diisi pengguna (catatan patch/meta dengan sumber dan versi). Analisis AI wajib
menyatakan keterbatasan bila data terbaru tidak tersedia.
"""

from __future__ import annotations

from typing import Any

from app.ai import provider
from app.ai.errors import AIError
from app.core.timeutil import now_iso
from app.database import database, repo

TOPICS = {
    "hero": "Analisis hero: kekuatan, kelemahan, role, dan item kunci.",
    "counter": "Hero counter dan alasan matchup.",
    "build": "Build item, urutan beli, dan alasan.",
    "emblem": "Emblem dan talent yang sesuai.",
    "spell": "Battle spell yang sesuai.",
    "draft": "Analisis draft dan komposisi tim.",
    "matchup": "Matchup lane dan cara bermain.",
    "rotation": "Rotasi awal dan prioritas lane.",
    "objective": "Prioritas objektif (turtle, lord, tower).",
    "teamfight": "Posisi dan eksekusi team fight.",
    "comeback": "Strategi comeback saat tertinggal.",
    "defense": "Pertahanan saat ditekan.",
    "phase": "Fase early, mid, dan late game.",
    "replay": "Kerangka review replay.",
    "stats": "Interpretasi statistik pertandingan.",
    "rank": "Coaching berdasarkan rank.",
    "meta": "Ringkasan meta berdasarkan catatan patch.",
}


class MlError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def knowledge_list(hero: str = "") -> list[dict]:
    if hero.strip():
        return repo.rows(
            "SELECT * FROM ml_records WHERE hero LIKE ? OR content LIKE ?"
            " ORDER BY created_at DESC LIMIT 50",
            (f"%{hero.strip()}%", f"%{hero.strip()}%"),
        )
    return repo.rows("SELECT * FROM ml_records ORDER BY created_at DESC LIMIT 100")


def add_knowledge(
    kind: str,
    content: str,
    hero: str = "",
    role: str = "",
    patch_version: str = "",
    source: str = "",
) -> dict:
    content = content.strip()
    if not content:
        raise MlError("Isi catatan wajib diisi.")
    if len(content) > 5000:
        raise MlError("Catatan terlalu panjang (maksimal 5000 karakter).")
    record_id = database.new_id()
    repo.insert(
        "INSERT INTO ml_records(id, kind, hero, role, patch_version, content, source,"
        " created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            record_id,
            (kind or "meta")[:40],
            hero.strip()[:60] or None,
            role.strip()[:40] or None,
            patch_version.strip()[:40] or None,
            content,
            source.strip()[:200] or None,
            now_iso(),
        ),
    )
    repo.audit("owner", "ml.knowledge.add", record_id, source[:120] or None)
    return repo.one("SELECT * FROM ml_records WHERE id = ?", (record_id,))  # type: ignore[return-value]


def delete_knowledge(record_id: str) -> None:
    if repo.delete("DELETE FROM ml_records WHERE id = ?", (record_id,)) == 0:
        raise MlError("Catatan tidak ditemukan.", 404)


def _context(hero: str, role: str) -> list[dict]:
    if hero.strip():
        records = knowledge_list(hero)
    else:
        records = repo.rows("SELECT * FROM ml_records ORDER BY created_at DESC LIMIT 8")
    if role.strip():
        records = [r for r in records if not r["role"] or role.lower() in (r["role"] or "").lower()] + [
            r for r in records if r["role"] and role.lower() not in (r["role"] or "").lower()
        ]
    return records[:8]


def analyze(
    topic: str,
    question: str = "",
    hero: str = "",
    role: str = "",
    rank: str = "",
) -> dict:
    if topic not in TOPICS:
        raise MlError("Jenis analisis tidak dikenal.")
    records = _context(hero, role)
    notes = "\n".join(
        f"- [{record['kind']}] {record['hero'] or 'umum'} | patch "
        f"{record['patch_version'] or 'tidak dicatat'} | sumber "
        f"{record['source'] or 'tidak dicatat'} | {record['content']}"
        for record in records
    )
    has_notes = bool(records)
    messages = [
        {
            "role": "system",
            "content": (
                "Kamu analis Mobile Legends: Bang Bang berbahasa Indonesia. Jawab "
                "terstruktur dan praktis. ATURAN KETAT: jangan mengarang win rate, "
                "statistik, angka patch, atau sumber. Jika catatan patch tidak "
                "diberikan, katakan bahwa analisis bersifat konseptual dan bukan data "
                "patch terbaru. Selalu tampilkan bagian 'Sumber & patch' yang "
                "mencantumkan catatan yang dipakai atau 'tidak ada data patch resmi'."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Jenis analisis: {topic} — {TOPICS[topic]}\n"
                f"Hero: {hero or '-'}\nRole: {role or '-'}\nRank: {rank or '-'}\n"
                f"Pertanyaan: {question or '-'}\n\n"
                + ("Catatan pengguna:\n" + notes if has_notes else "Catatan pengguna: (tidak ada)")
            ),
        },
    ]
    try:
        reply = provider.chat(messages)
    except AIError as error:
        raise MlError(str(error), error.status) from error

    sources = [
        {
            "kind": record["kind"],
            "hero": record["hero"],
            "patch_version": record["patch_version"],
            "source": record["source"],
            "created_at": record["created_at"],
        }
        for record in records
    ]
    return {
        "reply": reply,
        "sources": sources,
        "has_patch_data": has_notes,
        "note": (
            "Analisis memakai catatan yang kamu simpan."
            if has_notes
            else "Tidak ada catatan patch resmi tersimpan. Jawaban bersifat konseptual, bukan data meta terbaru."
        ),
        "topics": TOPICS,
    }
