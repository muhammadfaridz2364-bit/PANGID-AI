# Pengujian PANGID AI

## Perintah

```powershell
Set-Location "$HOME\PANGID-AI"

# 1. Pemeriksaan sintaks
python -m compileall -q main.py app scripts tests

# 2. Seluruh tes (server nyata di port acak + database sementara)
python -m unittest discover -s tests -v

# 3. Pemeriksaan lingkungan
python scripts/check_environment.py
```

Gunakan `.\.venv\Scripts\python.exe` jika memakai virtual environment.

## Cakupan tes (`tests/`)

| Kelompok | Yang diuji |
|---|---|
| Static | `/api/status`, `/api/health`, HTML/CSS/JS/favicon, header keamanan, path traversal, origin lintas situs, rute tak dikenal |
| Bootstrap | Data dashboard gabungan, status run coding |
| Settings | Update tema/target/nama, validasi tema, LAN wajib password |
| Memory | CRUD, pencarian, penolakan konten sensitif, jeda & resume |
| Tasks | CRUD tugas, validasi tenggat, sesi belajar, briefing |
| Learning | Kursus, progres, flashcard, submit kuis, analitik |
| Coding | Proyek/file, pemindaian keamanan, run nonaktif |
| Documents | Upload TXT, PPTX (2 slide, pemetaan halaman), ekstraksi PDF, format ditolak |
| Backup | Buat backup, unduh, restore, backup tidak ada |
| Auth | Hashing PBKDF2, alur perangkat LAN pending → approve → sesi, pencabutan, sesi kedaluwarsa |
| Chat | Streaming dengan Ollama tiruan, riwayat, slash command, edit, feedback, regenerate, stop, error Ollama offline |
| Migration | Impor database prototipe lama tanpa kehilangan pesan |
| Time | Offset WIB |
| Restore CLI | `scripts/restore.py` — daftar, verifikasi, dan restore backup lewat subprocess; menolak nama backup tak dikenal |

## Yang diuji secara manual (bukan otomatis)

- Chat nyata dengan Ollama `qwen2.5:1.5b` melalui `POST /api/chat` (streaming).
- Render dashboard dan navigasi halaman di browser (tanpa error konsol).
- Onboarding dapat dilewati dan tersimpan.

## Yang belum diuji / tidak dapat diuji di sini

- Akses dari HP fisik melalui LAN (butuh perangkat kedua).
- Kualitas jawaban AI untuk semua topik (bergantung model).
- PDF kompleks/hasil pindai (butuh sampel nyata dan OCR).
- Eksekusi kode (fitur sengaja nonaktif).
- Ketahanan jangka panjang (uji beban berjam-jam).

## Menambah tes

Tambahkan metode di kelas yang sesuai pada `tests/test_app.py`. Gunakan helper `call()` / `json_call()`. Untuk AI, tiru `ollama_client.chat_stream` agar tes tidak bergantung model dan cepat. Tes untuk skrip CLI (`scripts/restore.py`) ada di `tests/test_restore_script.py` dan menjalankan skrip sebagai subprocess.

## Standar kelulusan

- Semua tes harus lulus tanpa skip.
- Kompilasi bersih.
- Bug yang ditemukan diperbaiki, bukan tesnya dilonggarkan.
