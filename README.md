# PANGID AI 1.0

Asisten AI pribadi **offline-first** untuk belajar Informatika, pemrograman, dokumen, memori, tugas, dan analisis Mobile Legends.
Dibangun dengan **Python Standard Library + SQLite + Ollama**, tanpa FastAPI/Pydantic dan tanpa dependency pihak ketiga.

- Laptop: **http://127.0.0.1:8000**
- Zona waktu: **Asia/Jakarta (WIB)**, format 24 jam
- Tema: **Matrix Cyber / Dark Professional / Light Clean**
- Tipografi: **Fraunces + Inter / Space Grotesk / Source Serif 4** dibundel lokal (WOFF2, OFL), tetap offline
- Latar: **hujan karakter matrix** di canvas, warna mengikuti tema, otomatis mati saat "Kurangi animasi" aktif
- Model lokal: **qwen2.5:1.5b** melalui Ollama; model gratis lain yang sudah terpasang (mis. `gemma3:1b`, `llama3.2:1b`) bisa dipilih di **Settings → AI & Model**
- Provider opsional: **Google Gemini** (API key sendiri, disimpan terenkripsi DPAPI)

## Mulai cepat

```powershell
Set-Location "$HOME\PANGID-AI"   # wajib: launcher ada di folder ini, bukan di home
.\install.ps1          # cek Python, buat .venv opsional, cek Ollama
.\start.ps1            # jalankan aplikasi
```

Atau langsung:

```powershell
python main.py
```

Buka `http://127.0.0.1:8000`. Hentikan dengan `Ctrl+C` (shutdown aman).

**PowerShell 7 (`pwsh`)** — sama saja, launcher mendeteksi versinya sendiri:

```powershell
pwsh
Set-Location "$HOME\PANGID-AI"
.\start.ps1
```

Jika skrip diblokir kebijakan eksekusi, jalankan sekali tanpa mengubah kebijakan sistem:

```powershell
pwsh -ExecutionPolicy Bypass -File .\start.ps1        # PowerShell 7
powershell -ExecutionPolicy Bypass -File .\start.ps1  # Windows PowerShell 5.1
```

Jika berkas ZIP ditandai dari internet, `Unblock-File .\start.ps1, .\install.ps1` sekali saja.

Dari folder mana pun: `pwsh -File "$HOME\PANGID-AI\start.ps1"` (skrip pindah sendiri ke folder proyek).

## Fitur dan status nyata

| Modul | Status | Catatan |
|---|---|---|
| Dashboard | Berfungsi | Widget, drag-and-drop, jam WIB, status Ollama, RAM/disk, analitik, jadwal, aktivitas |
| AI Assistant | Berfungsi | Streaming Ollama, markdown, blok kode + salin, riwayat, cari, stop, regenerate, edit, feedback, lampiran dokumen, slash command |
| Smart Memory | Berfungsi | 4 lapisan, cari, edit, hapus, jeda, penolakan konten sensitif |
| Learning Center | Berfungsi | Kursus, progres 5 tingkat, flashcard, kuis AI + penilaian, analitik |
| Coding Lab | Berfungsi sebagian | Editor file per proyek, pemindai keamanan statis, penjelasan AI. **Run/terminal nonaktif** karena belum ada sandbox |
| Document Tutor | Berfungsi sebagian | TXT/MD/PPTX baik; PDF teks sederhana; PDF hasil pindai tidak terbaca |
| ML Analyst | Berfungsi | 17 jenis analisis, basis catatan patch pengguna, tanpa mengarang statistik |
| Tasks & Schedule | Berfungsi | Tugas, tenggat, prioritas, target harian/mingguan, timer, daily briefing |
| Settings | Berfungsi | Tampilan, AI, keamanan, memori, backup, jaringan, performa, tentang |
| Security | Berfungsi | Password PBKDF2, sesi, persetujuan perangkat, audit log, konfirmasi tindakan berisiko |
| Backup & Restore | Berfungsi | Backup SQLite terverifikasi, unduh, restore + backup pra-restore, harian otomatis |
| LAN | Tersedia, belum diuji dari HP fisik | Wajib password + login + persetujuan perangkat; tanpa HTTPS |
| AI online | Opsional | Gemini hanya aktif jika kamu menyimpan API key sendiri (terenkripsi DPAPI); default tetap Ollama lokal |
| Sandbox kode | Tidak aktif | Sesuai aturan: tidak memakai subprocess biasa sebagai "sandbox" |

Rincian batasan ada di bagian **Keterbatasan**.

## Struktur proyek

```text
PANGID-AI/
├─ main.py                 # entry point
├─ start.ps1 / install.ps1 # launcher PowerShell
├─ app/
│  ├─ api/routes.py        # seluruh endpoint JSON + streaming
│  ├─ core/                # config, server, logging, waktu
│  ├─ database/            # koneksi WAL, skema, migrasi, repo
│  ├─ ai/                  # Ollama client, prompt adaptif, chat service
│  ├─ memory/ learning/ coding/ documents/ ml_analyst/
│  ├─ security/auth.py     # password, sesi, perangkat, audit
│  ├─ backup/              # backup & restore
│  └─ system/              # settings, metrics, tasks
├─ frontend/               # SPA: html, css, 13 modul JS
├─ data/                   # database, dokumen, backup (runtime)
├─ docs/                   # dokumentasi lengkap
├─ tests/                  # 64 tes integrasi & unit
└─ scripts/                # check_environment.py, backup.ps1, restore.py, approve_device.py
```

## Akses dari HP (LAN)

1. Laptop dan HP harus di Wi-Fi yang sama.
2. Laptop: **Settings → Keamanan → atur password**.
3. Laptop: **Settings → Jaringan → aktifkan akses LAN**.
4. Restart aplikasi (`Ctrl+C`, lalu `python main.py`).
5. Buka `http://<IP-laptop>:8000` di HP, login, lalu setujui perangkat dari **Settings → Keamanan** di laptop.

Server tidak membuka port ke internet. HTTPS lokal belum tersedia; gunakan hanya di jaringan tepercaya.

## Pengujian

```powershell
python -m compileall -q main.py app scripts tests
python -m unittest discover -s tests -v
python scripts/check_environment.py
```

Hasil terakhir: **64 tes lulus**, kompilasi bersih. CI menjalankan perintah yang sama pada setiap push dan pull request.
Lihat `docs/TESTING.md` dan `docs/TEST-RESULTS.md`.

## Backup & shutdown

- Backup manual: **Settings → Backup**, atau `.\scripts\backup.ps1`.
- Restore dari terminal: `python scripts/restore.py list` menampilkan isi `data/backups/`, lalu `python scripts/restore.py restore data/backups/<nama-file>.db`.
- Backup otomatis harian dibuat saat aplikasi dijalankan jika belum ada dalam 24 jam.
- Restore selalu membuat backup pra-restore dan memeriksa integritas file.
- `Ctrl+C` menutup server, membatalkan generasi AI, checkpoint WAL, dan membersihkan file sementara. Database, riwayat, memori, dan progres **tidak dihapus**.

## Keterbatasan yang masih ada

- Eksekusi/terminal kode belum tersedia (butuh sandbox nyata yang teruji).
- Generator learning path khusus, knowledge map visual, dan presentation trainer belum dibuat; Learning Center menyediakan kursus, progres, flashcard, kuis, dan analitik.
- PDF hasil pindai (gambar) dan banyak PDF kompleks tidak dapat diekstrak tanpa library OCR.
- OCR, sinkronisasi cloud, dan HTTPS lokal belum ada. Provider Gemini bersifat opsional dan mengirim data ke Google saat dipilih.
- Pengingat hanya berupa Daily Briefing di aplikasi (tanpa notifikasi Windows/browser terjadwal).
- Akses LAN sudah diimplementasikan dan logika keamanannya diuji, tetapi belum diuji dari HP fisik; belum ada HTTPS lokal.
- Tidak ada installer `.exe`; distribusi berupa source + launcher PowerShell + arsip ZIP.

## Dokumentasi

- `docs/USAGE.md` — panduan penggunaan semua fitur
- `docs/DEVELOPMENT.md` — arsitektur, API, database, cara melanjutkan
- `docs/TROUBLESHOOTING.md` — masalah umum dan solusinya
- `docs/TESTING.md` — cara menjalankan dan cakupan tes
- `docs/DEPLOY.md` — cara menjalankan di laptop, LAN, atau VPS
- `docs/DEPLOY-FREE.md` — deploy publik gratis (Oracle Cloud Always Free + HTTPS)
- `docs/TEST-RESULTS.md` — hasil pengujian nyata
- `docs/BUGS-FIXED.md` — bug yang ditemukan dan diperbaiki
