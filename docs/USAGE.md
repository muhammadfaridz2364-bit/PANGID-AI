# Panduan Penggunaan PANGID AI

## 1. Menjalankan dan menghentikan

```powershell
Set-Location "$HOME\PANGID-AI"
python main.py
```

### PowerShell 7

Launcher yang sama berjalan di PowerShell 7 (`pwsh`); skrip mencetak versi PowerShell-nya saat mulai.

```powershell
pwsh
Set-Location "$HOME\PANGID-AI"   # WAJIB: .\start.ps1 hanya ada di folder ini
.\install.ps1      # sekali saja: cek Python + Ollama, buat .venv
.\start.ps1        # jalankan server, buka http://127.0.0.1:8000
```

Jika prompt masih menampilkan `~` (folder home), `Set-Location` belum dijalankan; itulah sebab galat `The argument '.\start.ps1' is not recognized`. Cek dengan `Get-Location` atau `Test-Path .\start.ps1`.

Dari folder mana pun, tanpa pindah direktori:

```powershell
pwsh -File "$HOME\PANGID-AI\start.ps1"
```

Skrip memindahkan dirinya ke folder proyek sendiri (`Set-Location $PSScriptRoot`), jadi database dan log tetap di `PANGID-AI`.

Log: `Get-Content "$HOME\PANGID-AI\logs\pangid.log" -Tail 30 -Wait`. Backup: `& "$HOME\PANGID-AI\scripts\backup.ps1"`. Restore: `python "$HOME\PANGID-AI\scripts\restore.py" list` menampilkan isi `data\backups\`, lalu `python "$HOME\PANGID-AI\scripts\restore.py" restore "$HOME\PANGID-AI\data\backups\<nama-file>.db"`.

Jika muncul `... cannot be loaded because running scripts is disabled on this system`:

```powershell
pwsh -ExecutionPolicy Bypass -File .\start.ps1
```

Itu hanya berlaku untuk satu proses dan tidak mengubah kebijakan sistem. Untuk berkas hasil ekstrak ZIP yang ditandai dari internet, jalankan sekali: `Unblock-File .\start.ps1, .\install.ps1`.

Ganti port bila 8000 dipakai: `$env:PANGID_PORT="8001"; .\start.ps1`. Hentikan dengan `Ctrl+C`, bukan menutup jendela.

Buka `http://127.0.0.1:8000`. Hentikan dengan `Ctrl+C`; aplikasi akan:

1. berhenti menerima permintaan baru,
2. membatalkan generasi AI yang aktif,
3. checkpoint database (WAL),
4. menutup server,
5. membersihkan file di folder `temp`,
6. mempertahankan database, riwayat, memori, dan progres.

## 2. Onboarding

Saat pertama dibuka, wizard menampilkan pengenalan, pemeriksaan RAM/disk/Ollama, pilihan nama dan tema, serta penjelasan privasi. Bisa dilewati. Jalankan ulang dengan menghapus pengaturan `setup_done` atau membuka Settings.

## 3. Navigasi dan dashboard

Menu dibuat ringkas supaya tidak membingungkan:

- **Harian** — Dashboard, AI Assistant, Tugas & Jadwal.
- **Belajar** — Learning Center, Document Tutor, My Progress.
- **Perkakas** (terlipat) — Coding Lab, ML Analyst, Memory. Klik untuk membuka; grup otomatis terbuka jika kamu membuka salah satu halaman itu.
- **Settings** di bagian bawah.

Panel menu menyingkir sendiri setelah **6 detik** tidak dipakai. Munculkan lagi dengan:

- mengarahkan kursor ke menu, atau
- mengklik tombol `›` di tepi kiri layar, atau
- menyentuh tepi kiri jendela.

Di layar sempit (HP/tablet) menu memakai tombol **☰ Menu** seperti sebelumnya.

Dashboard awal hanya menampilkan 5 kartu: sambutan, lanjut belajar, status AI, jadwal hari ini, dan aksi cepat. Kartu lain (jam, monitor sistem, progres, analitik, aktivitas, inspirasi) tetap ada — tambahkan lewat **Atur widget**, dan **Reset layout dashboard** di Settings mengembalikan ke 5 kartu ringkas.

## 4. AI Assistant

- Pilih **mode**: Mentor, Ngobrol, Belajar, Coding, ML Analyst, Dokumen.
- Tulis pesan, `Enter` mengirim, `Shift+Enter` baris baru.
- **Stop** menghentikan generasi; jawaban parsial tetap disimpan.
- **Ulangi** pada pesan AI menghapus jawaban terakhir dan membuat ulang.
- **Edit** pada pesanmu menghapus pesan setelahnya agar konsisten.
- **▲/▼** menyimpan feedback.
- **Unggah berkas** melampirkan dokumen (PDF/PPTX/TXT/MD) sebagai konteks.
- **Riwayat** dapat dicari; klik untuk membuka.

### Slash command

```text
/help /learn /quiz /code /doc /ml /clear /time /status /history /model
/backup /remember /memory /new
```

`/learn`, `/quiz`, `/code`, `/doc`, `/ml`, `/memory`, `/history` membuka halaman terkait. `/status` dan `/model` menanyakan kondisi Ollama yang sebenarnya. `/backup` membuat backup terverifikasi. `/remember <teks>` menyimpan memori setelah kamu mengetik perintah itu (dianggap persetujuan).

## 5. Learning Center

1. Tambah **kursus** (judul, mata pelajaran, deskripsi).
2. Catat **progres** topik dengan tingkat: Belum mulai, Sedang belajar, Mulai memahami, Memahami, Menguasai.
3. Buat **flashcard** manual atau dengan AI (klik kartu untuk membalik).
4. Buat **kuis** dari topik; jawaban benar dan penjelasan muncul setelah "Periksa jawaban". Skor dicatat sebagai progres.
5. **Analitik** menampilkan menit belajar 7 hari terakhir dari sesi timer nyata.

Kuis dan flashcard memakai model lokal; jika model kecil gagal menghasilkan JSON valid, aplikasi menampilkan error dan meminta coba lagi — tidak membuat pertanyaan palsu.

## 6. Coding Lab

- Buat proyek dan file, edit isi, simpan.
- **Pindai keamanan** mencari pola berisiko (`eval`, `os.system`, SQL yang digabung string, password hardcoded, dan lainnya).
- **Jelaskan** meminta AI menjelaskan kode dan potensi bug.
- **Run nonaktif**: eksekusi kode belum diizinkan sampai sandbox dengan isolasi CPU/RAM/waktu/file/jaringan tersedia dan teruji. Tombol tidak menyamar sebagai fitur jadi.

## 7. Document Tutor

- Unggah PDF, PPTX, TXT, atau MD (maksimal 30 MB).
- Status: `terbaca`, `sebagian`, atau `tidak_terbaca`.
- Dokumen dengan pemetaan halaman menampilkan penanda `[Halaman N]`; AI diminta merujuk halaman tersebut.
- **Ringkas**: seluruh dokumen atau halaman tertentu; hasil memisahkan isi dokumen dan penjelasan tambahan.
- **Buat flashcard** dari isi dokumen.
- PDF hasil pindai tidak dapat dibaca tanpa OCR dan akan ditandai.

## 8. ML Analyst

Pilih jenis analisis (hero, counter, build, emblem, spell, draft, matchup, rotation, objective, teamfight, comeback, defense, phase, replay, stats, rank, meta), isi hero/role/rank/pertanyaan, lalu **Analisis**.

Aplikasi tidak memiliki akses API statistik Moonton. Tambahkan **catatan patch** beserta versi dan sumber; AI wajib mencantumkan sumber tersebut dan menyatakan keterbatasan bila tidak ada. Win rate tidak akan dikarang.

## 9. Memory

- Empat lapisan: Working, Personal, Knowledge, Progress.
- Tambah memori hanya dengan menekan **Simpan memori** (atau `/remember`).
- Cari, edit, hapus, dan **Jeda memori**.
- Konten yang tampak seperti password/API key ditolak.
- Memori yang dijeda tidak dipakai sebagai konteks chat dan penambahan baru ditolak.

## 10. Tasks & Schedule

- Tambah tugas dengan tenggat (`datetime-local`) dan prioritas.
- Centang untuk selesai; hapus dengan konfirmasi.
- **Timer belajar**: mulai, lalu stop untuk menyimpan durasi nyata ke database.
- **Daily Briefing** merangkum tenggat hari ini, tugas lewat tenggat, dan capaian target harian/mingguan.
- Target diubah di **Settings → Tampilan**.

## 11. Settings

| Tab | Isi |
|---|---|
| Tampilan | Tema, **gaya font** (Classic serif / Modern sans / Literary serif penuh), nama sapaan, target harian/mingguan, reduced motion, tampil briefing, reset layout |
| AI & Model | Pilih provider (Ollama/Gemini), kelola API key Gemini, status model, lepas model dari RAM |
| Keamanan | Password, perangkat (setujui/cabut), cabut sesi, izin & batas, audit log |
| Memori & Data | Status memori, kebijakan data lokal |
| Backup | Buat backup, unduh, restore (dengan konfirmasi + backup pra-restore) |
| Jaringan | Aktifkan LAN, alamat laptop/HP, syarat password |
| Performa | RAM/disk/uptime, bersihkan temp, hentikan semua generasi AI, lepas model |
| Tentang | Versi, arsitektur, keterbatasan, daftar dokumentasi |

## 11a. Latar animasi

Setiap halaman punya latar hujan karakter (matrix rain) di lapisan belakang: karakter jatuh pelan, jejaknya memudar, dan warnanya mengikuti tema aktif (hijau di Matrix Cyber, biru di Dark Professional, hijau tua redup di Light Clean).

- Animasi berjalan sekitar 22 fps dan berhenti sendiri saat tab disembunyikan, jadi CPU tidak dipakai saat aplikasi ditinggal.
- Menyalakan **Kurangi animasi** di Settings → Tampilan mematikan animasi ini sepenuhnya (kanvas dikosongkan).
- Ukuran kanvas menyesuaikan jendela, termasuk saat jendela diubah ukurannya.
- Latar tidak bisa diklik dan tidak menghalangi teks atau tombol; seluruh konten berada di lapisan atas.

## 11b. Tipografi

Empat font dibundel di `frontend/assets/fonts/` (WOFF2, lisensi SIL Open Font License) sehingga tampilan tetap tajam dan tetap offline — tidak ada permintaan ke internet saat aplikasi berjalan:

- **Fraunces** — serif display dengan optical size, untuk judul dan angka besar.
- **Inter** — sans untuk antarmuka, tabel, tombol, dan input.
- **Space Grotesk** — sans geometris untuk judul pada gaya Modern.
- **Source Serif 4** — serif teks untuk gaya Literary.

Gaya yang tersedia:

- **Classic** — judul Fraunces, UI Inter. Seimbang dan hangat.
- **Modern** — judul Space Grotesk, UI Inter. Tegas dan teknis.
- **Literary** — seluruh antarmuka Source Serif 4, judul Fraunces. Seperti buku.

Jika font gagal dimuat, tampilan otomatis memakai font Windows (Segoe UI, Georgia, Cambria) sebagai cadangan. Berkas lisensi ada di folder yang sama (`OFL-*.txt`).

Ganti di **Settings → Tampilan → Gaya font**, lalu Simpan.

## 11c. Google Gemini (opsional)

Secara default PANGID AI memakai Ollama lokal dan tidak mengirim data ke mana pun. Gemini hanya aktif kalau kamu menginginkannya.

1. Buat API key di Google AI Studio (halaman API keys).
2. Buka **Settings → AI & Model**.
3. Tempel kunci di **API Key Gemini**, lalu klik **Simpan kunci**.
4. Klik **Uji kunci** — aplikasi memanggil `GET /v1beta/models/<model>` milik Google dan menampilkan hasil sebenarnya (valid/tidak, tanpa mengarang).
5. Pilih sumber jawaban **Google Gemini**, lalu tentukan model. Daftar saran diambil langsung dari `models.list` Google setelah API key tersimpan, jadi model baru muncul tanpa memperbarui aplikasi; kalau kunci belum ada atau Google tidak terjangkau, dipakai saran cadangan (`gemini-3.5-flash-lite`, `gemini-3.8-flash`). Nama model lain tetap bisa diketik. Setelah itu klik **Simpan provider**. Model 2.5 dibatasi untuk pengguna lama dan bisa gagal 404 di project baru.

Catatan penting:

- Saat Gemini aktif, isi percakapan dan teks dokumen yang dilampirkan dikirim ke server Google. Kembali ke **Ollama lokal** kapan saja.
- API key disimpan di `data/secrets/` dan dienkripsi dengan Windows DPAPI, sehingga hanya akun Windows pemilik aplikasi yang bisa membukanya. Kunci tidak pernah masuk database, tidak pernah dikirim ke browser, dan tidak dicatat di log.
- **Hapus kunci** menghapus berkas rahasia dan otomatis mengembalikan provider ke Ollama.
- Kuota, biaya, dan kebijakan data mengikuti akun Google kamu; aplikasi tidak menambahkan langganan apa pun.
- Jika internet mati atau kunci ditolak, chat menampilkan pesan error yang jelas dan tidak berpindah provider diam-diam.

## 12. Keamanan

- Password disimpan sebagai hash PBKDF2-SHA256 (200.000 iterasi), bukan teks biasa.
- Sesi berupa token acak; database hanya menyimpan hash token.
- Perangkat LAN baru berstatus **menunggu** sampai disetujui di laptop.
- Percobaan login dibatasi 5 kali per menit per IP.
- Header keamanan: CSP, `X-Frame-Options: DENY`, `nosniff`, `no-referrer`.
- Permintaan lintas-origin untuk perubahan data ditolak.
- Path traversal diblokir; file hanya dilayani dari folder `frontend`.

## 13. Backup dan restore

- Backup memakai API backup SQLite, aman saat database aktif.
- File diverifikasi dengan `PRAGMA integrity_check`.
- Restore membuat backup `pre_restore` lebih dulu, lalu menerapkan migrasi.
- Unduh backup lewat tombol **Unduh** di Settings → Backup.
- Simpan file backup di tempat aman; backup memuat database (termasuk hash password).

## 14. Akses HP

Lihat README bagian "Akses dari HP (LAN)". Ringkasnya: atur password → aktifkan LAN → restart → buka `http://<IP-laptop>:8000` → login → setujui perangkat dari laptop.
