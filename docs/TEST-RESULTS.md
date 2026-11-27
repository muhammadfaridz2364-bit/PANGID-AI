# Hasil Pengujian PANGID AI 1.0

> **Arsip.** Laporan ini merekam kondisi pada 26 November 2026 (`Ran 47 tests`). Jumlah tes kini 64; angka di bawah tidak diperbarui agar catatan historis tetap utuh.

Tanggal: **26 November 2026** (WIB)
Lingkungan: Windows, Python 3.14.7, SQLite 3.50.4, Ollama 0.40.18, model `qwen2.5:1.5b`, RAM 7,67 GB, disk bebas ~280 GB.

## 1. Pemeriksaan sintaks

```powershell
python -m compileall -q main.py app scripts tests
```

**Hasil:** exit code 0 (bersih).

## 2. Tes otomatis

```powershell
python -m unittest discover -s tests -v
```

**Hasil:** `Ran 47 tests ... OK` (semua lulus, tanpa skip).

Tes baru: validasi `font_style` — `serif` diterima, nilai asing (`comic`) ditolak HTTP 422.
Tes baru (perbaikan konteks AI): perluasan pesan lanjutan (`gas`, `lanjut`, `oke`), pesan topik pendek yang tidak boleh diperluas (`gas alam itu apa`), perluasan tidak dilakukan tanpa riwayat, batas karakter riwayat, dan pemeriksaan bahwa pesan yang diperluas benar-benar sampai ke Ollama lewat `/api/chat`.
Tes baru (penyederhanaan UI): dashboard default 5 widget dan pemetaan daftar widget lama ke tampilan ringkas, serta widget tersembunyi (`system`, `analytics`) masih dapat diaktifkan kembali.
Tes baru (tipografi): empat font WOFF2 bundel dilayani HTTP 200 dengan `Content-Type: font/woff2`.
Tes baru (provider AI): default Ollama, API key Gemini tersimpan tapi tidak pernah dikembalikan ke klien, provider asing ditolak 422, chat memakai Gemini saat dipilih (HTTP ditiru), error jelas saat kunci belum ada, dan hapus kunci mengembalikan provider ke Ollama.

Cakupan: static/keamanan header, path traversal, cross-origin, status/bootstrap, settings (validasi), memory (CRUD, sensitif, jeda), tasks + sesi belajar + briefing, learning (kursus/progres/flashcard/kuis/analitik), coding (file/scan/run nonaktif), dokumen (TXT, PPTX 2 slide, PDF, format ditolak), backup (buat/unduh/restore), auth (hash, perangkat pending→approve→sesi, revoke, sesi kedaluwarsa), chat (streaming dengan Ollama tiruan, slash, edit, feedback, regenerate, stop, error offline), migrasi database lama, WIB.

## 3. Pemeriksaan lingkungan

```powershell
python scripts/check_environment.py
```

**Hasil:** 11 OK, 1 peringatan (venv tidak aktif saat dijalankan), 0 gagal.
Ollama aktif, model tersedia, folder dapat ditulis, RAM/disk terbaca.

## 4. Uji AI lokal nyata

`POST /api/chat` dengan pesan "Sebutkan tiga langkah belajar algoritma secara singkat." (mode mentor, streaming).

**Hasil:** streaming `delta` diterima, jawaban Bahasa Indonesia tersimpan ke `messages` dan percakapan baru. Tidak ada error.

## 5. Uji UI di browser

- Dashboard dirender dengan data nyata (RAM, disk, status Ollama, jam WIB, analitik).
- Navigasi ke AI Assistant dan Settings berhasil.
- Onboarding dapat dilewati; pengaturan tersimpan (`PUT /api/settings`, `POST /api/onboarding/complete`).
- **Console browser: kosong (tanpa error).** Semua aset JS/CSS/favicon HTTP 200.

Catatan: pengujian UI tidak menelusuri setiap tombol/form; form inti diuji melalui API otomatis.

## 6. Uji shutdown

Instance kedua pada port 8001 dijalankan di terminal interaktif, lalu `Ctrl+C`.

**Hasil:**
- `Perintah berhenti diterima (Ctrl+C).`
- `Shutdown selesai; 0 file sementara dibersihkan.`
- `PANGID AI OFFLINE.`
- exit code **0**, port 8001 tertutup.
- Setelah shutdown: `PRAGMA integrity_check` = **ok**, skema v2, riwayat pesan tetap ada.

## 7. Pengukuran sumber daya

| Metrik | Nilai |
|---|---|
| Working set proses Python (server, Chrome terhubung) | **35.938.304 byte ≈ 34,3 MB** |
| CPU time proses setelah ~5 menit | **1,0 detik** |
| RAM sistem saat model aktif | **93% (7,15 / 7,67 GB)** — sebagian besar dipakai model Ollama |
| Ukuran database | **260 KB** |
| Backup otomatis pertama | 260 KB, status terverifikasi |

Catatan: RAM sistem tinggi karena model 1.5B dimuat; gunakan Settings → Performa → "Lepas model dari RAM" bila tidak dipakai. Server PANGID sendiri ringan.

## 8. Bug yang ditemukan saat pengujian

Lihat `docs/BUGS-FIXED.md` (14 perbaikan). Yang paling berdampak:

1. Migrasi gagal pada database prototipe lama (`no such column: conversation_id`) → adopsi arsip + impor data.
2. Koneksi backup SQLite tidak ditutup (risiko file terkunci di Windows).
3. Timestamp sesi belajar UTC → dinormalisasi ke WIB.
4. Toggle notifikasi tanpa fungsi → sekarang mengatur kartu briefing.

## 9. Yang belum diuji

- Akses LAN dari HP fisik (butuh perangkat kedua); logika login/persetujuan perangkat diuji otomatis.
- PDF hasil pindai/OCR dan variasi PDF kompleks.
- Eksekusi kode (fitur sengaja nonaktif).
- Uji beban/soak berjam-jam dan banyak pengguna bersamaan.
- Kualitas jawaban model untuk seluruh domain (bergantung `qwen2.5:1.5b`).

## 10. Uji ulang percakapan lanjutan (26 November 2026, 07:57 WIB)

Kasus: percakapan mode Mentor, pesan pertama "Sebutkan tiga langkah belajar algoritma secara singkat.", lalu pesan `gas`.

**Sebelum perbaikan:** balasan `gas` menjelaskan gas sebagai bahan kimia (topik hilang).
**Sesudah perbaikan** (lewat HTTP ke server nyata, `POST /api/chat`):

```
Tentu, berikut adalah penjelasan singkat dan kontekstual untuk setiap langkah belajar algoritma:
1. **Memahami Konsep Dasar**: ... contoh bilangan prima ...
2. **Praktekkan Dengan Contoh**: ...
3. **Praktekkan Dengan Program**: ...
```

Percakapan uji dihapus kembali (`DELETE /api/conversations/{id}` → 200). Waktu jawaban 9-21 detik pada CPU dengan `qwen2.5:1.5b`.

## 11. Uji penyederhanaan UI (26 November 2026, 08:03 WIB)

Diperiksa di browser pada viewport 1400×900 (server nyata, PID 13580):

- Grup menu `Harian` dan `Belajar` tampil; `Perkakas` terlipat (`#nav-more` hidden) saat halaman Dashboard.
- Sidebar menyingkir otomatis setelah 6 detik tanpa interaksi (`side-collapsed` aktif, lebar 1 px) dan tombol `›` muncul.
- Klik `›` membuka kembali sidebar (lebar 238 px).
- Klik `Perkakas` membuka grup; membuka `#/coding` membuat grup terbuka otomatis dan item aktif benar.
- Dashboard menampilkan 5 kartu: `welcome`, `continue`, `ai`, `schedule`, `quick`.
- Console browser kosong (tanpa error).

Catatan: pengujian tidak menyentuh setiap tombol halaman dan tidak mengambil tangkapan layar; verifikasi dilakukan lewat DOM, computed style, dan log console.

## 12. Uji tipografi bundel (26 November 2026, 08:09 WIB)

Empat font WOFF2 (Fraunces, Inter, Space Grotesk, Source Serif 4) di `frontend/assets/fonts/`, total ±260 KB, lisensi OFL disertakan.

- `document.fonts.check()` benar untuk keempat font; `document.fonts.size` = 4.
- Classic → body **Inter**, judul **Fraunces**.
- Modern → body **Inter**, judul **Space Grotesk**.
- Literary → body **Source Serif 4**, judul **Fraunces**.
- Semua permintaan font HTTP 200, tidak ada 404; console kosong.
- Ukuran `h1` 30 px dengan letter-spacing -0.015em; `h2` 12,5 px letter-spacing 2 px.

Fallback tetap tersedia: jika berkas font hilang, CSS memakai Segoe UI/Georgia/Cambria dari Windows.

## 13. Uji launcher di PowerShell 7 (26 November 2026, 08:12 WIB)

Lingkungan: `pwsh` **7.7.0**, execution policy `LocalMachine = RemoteSigned`.

- `pwsh -NoProfile -ExecutionPolicy Bypass -File ./install.ps1` → pemeriksaan lingkungan **12 OK, 0 peringatan, 0 gagal** (Python 3.14.7 dari `.venv`, Ollama aktif, model `qwen2.5:1.5b`).
- `PANGID_PORT=8001 pwsh -NoProfile -File ./start.ps1` → mencetak `PANGID AI - memulai...`, `PowerShell 7.7.0`, `Python 3.14.7`, lalu `berjalan di http://127.0.0.1:8001`; `GET /` → **200**.
- Instance uji dihentikan kembali; server utama di port 8000 tidak terganggu.
- `Ctrl+C` tetap memakai jalur shutdown aman yang sudah diuji (checkpoint WAL, exit 0).

## 14. Uji provider Gemini (26 November 2026, 08:31 WIB)

Uji DPAPI (langsung di Python):

- `secrets_store.set_secret()` menulis `dpapi_check.bin` 294 byte; string asli **tidak ditemukan** di dalam berkas (terenkripsi).
- `get_secret()` mengembalikan nilai yang sama persis; `delete_secret()` menghapus berkas.

Uji endpoint pada server nyata (port 8000):

- `POST /api/settings/gemini-key` → 200, `gemini_key_set: true`.
- `GET /api/settings` → nilai kunci **tidak ada** di respons (dicek dengan pencarian string pada JSON).
- `PUT /api/settings {"ai_provider":"gemini"}` → 200; `/api/status` melaporkan `provider: gemini`, `model: gemini-2.5-flash (Gemini)`.
- `POST /api/settings/gemini-test` dengan kunci palsu → 400 dari server Google: `API key not valid. Please pass a valid API key.` — membuktikan jalur jaringan dan pemetaan error bekerja nyata, bukan tiruan.
- Kembali ke `ollama` → 200; `DELETE /api/settings/gemini-key` → 200, `gemini_key_set: false`, provider kembali `ollama`.

UI: tab **Settings → AI & Model** dirender tanpa error (console kosong) dengan kontrol Provider AI, API Key Gemini, dan AI Lokal (Ollama).

Belum diuji: penjawaban nyata dari Gemini dengan kunci valid (butuh kunci milik pengguna).

## 15. Uji latar matrix (26 November 2026, 08:52 WIB)

Diuji di browser pada server nyata (1280×820):

- Kanvas `#matrix-rain` berukuran 1280×820, `position: fixed`, `pointer-events: none`, opacity 0.26 (dark), dan konten aplikasi berada di lapisan atas (`z-index: 1`).
- `getImageData` menemukan 4.168 piksel terang pada sampel 800×700 → benar-benar digambar, bukan kanvas kosong.
- Dua cuplikan `toDataURL` 400 ms terpisah berbeda → animasi berjalan.
- Tema Matrix menghasilkan rata-rata warna glyph (44,122,78) = hijau; tema Dark (110,168,254) = biru → warna mengikuti tema.
- Mengaktifkan `reduced_motion` mengosongkan kanvas (0 piksel) dan mematikannya; mematikannya kembali menghidupkan animasi.
- Console bersih; dua peringatan `willReadFrequently` berasal dari skrip pengujian saya, bukan dari aplikasi.

Catatan: pengujian dilakukan lewat API kanvas (piksel), bukan tangkapan layar; kerapian visual silakan dinilai langsung di browser.
