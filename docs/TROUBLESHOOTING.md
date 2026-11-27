# Troubleshooting PANGID AI

## Aplikasi tidak mau start

**Port 8000 dipakai**
```powershell
netstat -ano | Select-String ":8000"
```
Hentikan proses yang benar (cek PID-nya dulu), atau jalankan dengan port lain:
```powershell
$env:PANGID_PORT = "8001"
python main.py
```

**PowerShell memblokir `start.ps1`**
```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```
Jangan mengubah kebijakan keamanan sistem secara permanen.

**Error database / skema**
Lihat `logs/pangid.log`. Aplikasi membuat backup sebelum migrasi di `data/backups/`. Jangan hapus database; restore backup lewat Settings.

## Ollama

**"Ollama tidak aktif"**
```powershell
ollama --version
Invoke-RestMethod http://localhost:11434/api/tags
Start-Process "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
```

**"Model belum tersedia"**
```powershell
ollama list
ollama pull qwen2.5:1.5b
```
Pengunduhan model memakai ruang disk dan RAM; lakukan hanya saat diperlukan.

**Jawaban lambat**
Model 1.5B pada CPU bisa lambat untuk jawaban panjang. Gunakan mode singkat, tutup aplikasi berat lain, dan lepas model dari Settings → Performa saat tidak digunakan.

**Jawaban terputus**
Klik **Stop** atau tunggu; jawaban parsial disimpan. Cek `logs/pangid.log`.

## Gemini (opsional)

**"API key Gemini belum disimpan"**
Buka Settings → AI & Model, tempel kunci dari Google AI Studio, klik **Simpan kunci**.

**"API key not valid" / 400/401**
Kunci salah atau sudah dihapus di Google. Buat kunci baru, simpan, lalu **Uji kunci**.

**"Kuota Gemini habis ... (429)"**
Kuota gratis akun Google kamu habis. Tunggu reset, ganti kunci/proyek, atau kembali ke provider Ollama.

**"Tidak dapat menghubungi Gemini"**
Tidak ada koneksi internet atau DNS diblokir. Aplikasi tetap bisa dipakai penuh dengan Ollama lokal (Settings → AI & Model → Simpan provider → Ollama).

**Kunci hilang setelah ganti akun Windows**
DPAPI mengikat kunci ke akun Windows. Simpan ulang kuncinya; ini perilaku yang diharapkan dan tanda penyimpanan memang terenkripsi.

## RAM tinggi

- Model Ollama yang aktif memakai RAM besar. Settings → Performa → **Lepas model dari RAM**.
- Dashboard menampilkan RAM nyata; angka tinggi saat model aktif adalah wajar.
- Aplikasi tidak dapat mengosongkan seluruh RAM Windows; hanya resource miliknya.

## Chat / halaman tidak memuat

- Buka DevTools browser (F12) dan lihat Console/Network.
- Pastikan `/api/status` merespons.
- Muat ulang dengan `Ctrl+F5` (aset JS/CSS memakai cache `no-cache`).
- Cek `logs/pangid.log` untuk kesalahan server.

## Akses dari HP gagal

1. Pastikan laptop dan HP di Wi-Fi yang sama.
2. Settings → Keamanan: atur password.
3. Settings → Jaringan: aktifkan LAN, simpan.
4. **Restart aplikasi** (binding host berubah).
5. Di laptop, cek alamat IP yang ditampilkan.
6. Buka `http://<IP>:8000` di HP.
7. Login, lalu setujui perangkat di laptop (Settings → Keamanan).
8. Jika masih gagal, izinkan Python di Windows Firewall untuk **jaringan privat** saja. Jangan membuka port ke internet.

## Perangkat "menunggu persetujuan"

Buka PANGID AI di laptop → Settings → Keamanan → **Setujui** perangkat tersebut. Jika perangkat tidak dikenal, **Cabut** dan ganti password.

## Lupa password

Tidak ada pemulihan otomatis (memang untuk keamanan). Dari laptop, buka Settings → Keamanan → Hapus password (butuh password saat ini). Jika benar-benar lupa:
1. Backup database (`data/backups` atau salin `data/pangid.db` saat aplikasi berhenti).
2. Hentikan aplikasi.
3. Hapus baris pengaturan password dengan Python:
```powershell
python -c "import sqlite3; c=sqlite3.connect('data/pangid.db'); c.execute(\"DELETE FROM settings WHERE key='security.password_hash'\"); c.execute('DELETE FROM sessions'); c.commit(); c.close()"
```
4. Jalankan aplikasi dan atur password baru.
Ini menghapus kredensial, bukan data lain.

## Dokumen tidak terbaca

- PDF hasil pindai/foto tidak punya lapisan teks → butuh OCR yang belum tersedia.
- PDF terenkripsi tidak didukung.
- PPTX harus format Office Open XML (`.pptx`), bukan `.ppt` lama.
- Status `sebagian` berarti hanya sebagian halaman yang berhasil diekstrak.

## Eksekusi kode tidak tersedia

Itu disengaja. PANGID AI belum memiliki sandbox teruji. Jangan mengaktifkan `subprocess` sebagai pengganti tanpa isolasi. Fitur editor, pemindai, dan penjelasan tetap berfungsi.

## Backup / restore

- Backup gagal: pastikan disk cukup dan folder `data/backups` dapat ditulis.
- Restore ditolak: file backup gagal `PRAGMA integrity_check`; pilih backup lain.
- Setelah restore, data setelah titik backup hilang (backup pra-restore tetap ada).

## Log dan pembersihan

- Log: `logs/pangid.log` (rotasi 1 MB × 4).
- Temp: Settings → Performa → Bersihkan file sementara, atau otomatis saat shutdown.
- Jangan menghapus `data/pangid.db`, `data/documents`, atau `data/backups` secara manual tanpa backup.

## FastAPI/Pydantic tidak dipakai

Jika pernah muncul error DLL Pydantic Core di lingkungan ini, PANGID AI 1.0 sengaja menghindari FastAPI dan sepenuhnya memakai Standard Library. Jangan menonaktifkan Windows Security atau Application Control untuk mengatasinya.
