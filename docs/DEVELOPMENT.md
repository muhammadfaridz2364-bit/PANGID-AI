# Panduan Pengembangan PANGID AI

## Prinsip

- **Modular monolith** dengan Python Standard Library.
- **Offline-first**: data di SQLite lokal, AI melalui Ollama localhost.
- **Tidak ada dependency pihak ketiga** agar kompatibel dengan kebijakan Windows Application Control yang sebelumnya memblokir Pydantic Core/FastAPI.
- **Tidak mengklaim fitur yang belum ada**. Eksekusi kode tetap nonaktif; provider online hanya Gemini dan hanya bila pengguna menyimpan API key sendiri.

## Alur permintaan

```text
Browser (SPA)
  → app/core/server.py (HTTP, cookie, batas body, header keamanan)
  → app/api/routes.py (routing, autentikasi, validasi, error JSON)
  → service (chat, learning, documents, memory, ml, tasks, backup, auth)
  → app/database (koneksi per operasi, WAL, foreign key, transaksi)
  → Ollama (local) untuk jawaban AI
```

Streaming chat: `POST /api/chat` mengembalikan `application/x-ndjson`; setiap baris adalah event:

```json
{"type":"meta","conversation_id":"...","user_message":{...}}
{"type":"delta","text":"potongan jawaban"}
{"type":"done","message":{"id":"...","content":"..."},"stopped":false}
{"type":"error","message":"...","code":"ollama_offline"}
```

## Modul utama

| File | Tanggung jawab |
|---|---|
| `main.py` | direktori, logging, migrasi, backup harian, binding LAN, shutdown |
| `app/core/config.py` | path, port, model, batas body, cookie, tema |
| `app/core/server.py` | HTTP server, static, routing API, stream, security header |
| `app/api/routes.py` | seluruh endpoint, middleware akses, same-origin |
| `app/ai/ollama_client.py` | streaming, status model, unload, error |
| `app/ai/response_engine.py` | prompt per mode, adaptive hints, slash command |
| `app/ai/chat_service.py` | riwayat, simpan pesan, stop/regenerate/edit/feedback |
| `app/security/auth.py` | hash password, sesi, perangkat, audit, rate limit |
| `app/database/schema.py` | skema v1 dan v2 |
| `app/database/migrations.py` | migrasi `user_version`, adopsi database lama |
| `app/backup/backup_manager.py` | backup, verifikasi, restore, retensi |
| `app/system/metrics.py` | RAM/disk/uptime, generasi aktif, IP LAN |
| `app/system/settings_service.py` | whitelist & validasi pengaturan |
| `app/system/tasks_service.py` | tugas, sesi belajar, briefing |
| `app/documents/document_service.py` | ekstraksi PDF/PPTX, ringkasan, flashcard |
| `app/learning/learning_center.py` | kursus, progres, flashcard, kuis, analitik |
| `app/coding/coding_lab.py` | proyek/file, pemindai, penjelasan, status run |
| `app/ml_analyst/ml_analyst.py` | analisis MLBB + basis catatan patch |
| `app/memory/memory_manager.py` | memori 4 lapisan, jeda, sensitivitas |

## API ringkas

Semua respons JSON memakai `{"ok": true, ...}` atau `{"ok": false, "error": "..."}`.

**Publik**

```text
GET  /api/status            GET /api/health
GET  /api/auth/me           POST /api/auth/login
```

**Dashboard / sistem**

```text
GET  /api/bootstrap         GET /api/system
POST /api/system/unload-model
POST /api/system/cleanup-temp
POST /api/system/stop-ai
GET  /api/audit
```

**Settings / keamanan**

```text
GET/PUT /api/settings
POST /api/security/password
POST /api/security/password/remove
GET  /api/devices
POST /api/devices/{id}/approve
POST /api/devices/{id}/revoke
POST /api/sessions/revoke-all
POST /api/onboarding/complete
```

**Chat**

```text
GET    /api/conversations?q=
POST   /api/conversations
PATCH  /api/conversations/{id}
DELETE /api/conversations/{id}
GET    /api/conversations/{id}/messages
POST   /api/chat                 (JSON untuk slash command, NDJSON untuk AI)
POST   /api/chat/stop
POST   /api/chat/regenerate
PATCH  /api/messages/{id}
POST   /api/messages/{id}/feedback
GET    /api/models
```

**Memori / belajar / coding / dokumen / ML / tugas / backup** — lihat `app/api/routes.py`; polanya konsisten `GET/POST/PATCH/DELETE` dengan id UUID.

## Database

SQLite di `data/pangid.db`, mode WAL, `foreign_keys=ON`, `busy_timeout=5000`.
Semua id berupa UUID string; timestamp ISO-8601 WIB.

Skema v1: `users, settings, conversations, messages, memories, learning_records, courses, documents, projects, ml_records, tasks, ai_providers, audit_logs, backup_records`.

Skema v2 menambah: `devices, sessions, flashcards, code_files, study_sessions, quiz_attempts, document_texts, message_feedback`.

Menambah skema:

1. Tambahkan konstanta SQL baru di `app/database/schema.py`.
2. Tambahkan `(versi, SQL)` di `MIGRATIONS` (`app/database/migrations.py`).
3. Migrasi otomatis membuat backup sebelum diterapkan pada database berisi.
4. Tambahkan tes di `tests/test_app.py`.

## Keamanan

- Loopback dianggap perangkat utama dan dipercaya; LAN wajib sesi.
- Sesi: token acak 32 byte; DB menyimpan SHA-256 token; masa berlaku 7 hari.
- Perangkat baru dari LAN tidak mendapat sesi sebelum disetujui.
- Mutasi lintas-origin ditolak melalui header `Origin`.
- Path statis di-resolve dan harus berada di `frontend/`.
- Body JSON dibatasi 200 KB; upload 30 MB (base64); chat 8.000 karakter.

## Menambah fitur

1. Buat service baru di folder modul (contoh `app/x/service.py`).
2. Tambahkan route tipis di `app/api/routes.py` dengan validasi input.
3. Tambahkan UI di `frontend/js/`; daftarkan `PAGES.nama` dan tautan nav.
4. Tambahkan tes API (dan tes unit logika penting).
5. Jalankan kompilasi + seluruh tes; jangan menandai selesai sebelum lulus.

## Yang sengaja belum dibuat

- Sandbox eksekusi kode. Alternatif aman: Docker/WSL2 dengan batas CPU/RAM/waktu, jaringan nonaktif, dan pemasangan read-only. Jangan menyebut subprocess sebagai sandbox.
- Provider AI online: lihat `app/ai/provider.py` dan `app/ai/gemini_client.py`. Kunci disimpan terenkripsi Windows DPAPI (`app/ai/secrets_store.py`), tidak pernah dikirim ke browser atau dicatat di log.
- HTTPS lokal. Dapat memakai sertifikat lokal (`localhost`/mDNS) tanpa membuka port ke internet.
- OCR PDF. Butuh library tambahan; dokumentasikan kompatibilitasnya dengan Python 3.14.

## Gaya kode

- Python 3.11+ compatible, type hints sederhana, docstring Indonesia.
- Tidak menelan exception tanpa log; error pengguna dikembalikan sebagai JSON.
- Tidak menambah dependency tanpa pemeriksaan kompatibilitas Python 3.14 dan kebijakan keamanan Windows.
