# Deploy gratis yang benar-benar bisa: Oracle Cloud Always Free

PANGID AI adalah **satu proses Python yang hidup terus**, memakai **SQLite di disk**, dan secara default memanggil **Ollama lokal**. Vercel, Netlify, dan platform serverless lain tidak bisa menjalankan ini apa adanya: tidak ada proses panjang, tidak ada Ollama, dan file SQLite hilang saat fungsi dibekukan.

Jalur gratis yang paling cocok adalah **Oracle Cloud Always Free**: satu VM ARM dengan root, disk permanen, dan IP publik. Aplikasi berjalan tanpa diubah, dan Ollama tetap bisa dipakai.

> Ringkasan kuota Always Free per November 2026: **2 OCPU + 12 GB RAM ARM** (satu VM 2/12 atau dua VM 1/6), **200 GB block storage**, **10 TB keluar/bulan**, plus dua VM AMD micro 1 GB. Kuota bisa berubah; cek console Oracle. Kartu kredit/debit diperlukan untuk verifikasi, tetapi tidak ditagih selama tetap di kuota Always Free.

Kalau kapasitas ARM penuh, pakai **AMD micro 1 GB** dan **Gemini** (tanpa Ollama). Aplikasi tetap jalan; model lokal tidak muat di 1 GB.

---

## 1. Buat VM Oracle Cloud

1. Daftar di <https://cloud.oracle.com/free>. Pilih **home region** yang dekat (mis. Singapore); region ini permanen.
2. Verifikasi nomor HP dan kartu. Kartu hanya untuk verifikasi; jangan upgrade ke akun berbayar.
3. Buka **Compute → Instances → Create instance**.
4. Isi:
   - **Name**: `pangid`
   - **Image**: Ubuntu 24.04 (atau 22.04)
   - **Shape**: `VM.Standard.A1.Flex` → **2 OCPU, 12 GB memory**
   - **Boot volume**: 50 GB (masih dalam 200 GB gratis)
   - **Networking**: buat VCN baru, centang **Assign a public IPv4 address**
   - **SSH keys**: unggah public key `~/.ssh/id_ed25519.pub` atau tempel isinya
5. Klik **Create**. Kalau muncul `Out of host capacity`, coba availability domain lain, tunggu, atau pakai shape AMD micro.
6. Catat **Public IP address**.

## 2. Buka port 80/443 (bukan 8000)

Di **Networking → Virtual Cloud Networks → subnet publik → Security Lists → Default Security List**, tambahkan ingress:

| Source | Protocol | Port | Untuk |
|---|---|---|---|
| `0.0.0.0/0` | TCP | 80 | HTTP → redirect HTTPS |
| `0.0.0.0/0` | TCP | 443 | HTTPS |
| IP rumahmu/32 | TCP | 22 | SSH (lebih aman) |

**Jangan** membuka port 8000. Port itu hanya untuk Caddy di dalam VM.

## 3. Masuk ke VM

Dari PowerShell/terminal laptop:

```bash
ssh ubuntu@<IP-VM>
```

Di dalam VM, pasang Python dan siapkan folder:

```bash
sudo apt update
sudo apt install -y python3 git curl ufw
sudo mkdir -p /opt/pangid
sudo chown "$USER":"$USER" /opt/pangid
```

## 4. Salin aplikasi

Pilih salah satu.

**Dari GitHub** (setelah perubahan di laptop di-push):

```bash
git clone https://github.com/muhammadfaridz2364-bit/PANGID-AI.git /opt/pangid
```

**Dari laptop tanpa GitHub** — jalankan di PowerShell/terminal laptop, bukan di VM:

```powershell
# Windows PowerShell
scp -r "C:\Users\MUHAMMAD FARIDZ\PANGID-AI" ubuntu@<IP-VM>:/tmp/pangid
```

Lalu di VM:

```bash
rm -rf /opt/pangid && mv /tmp/pangid /opt/pangid
```

Jangan menyalin `.venv/`, `data/`, `logs/`, atau `release/` dari laptop kalau tidak perlu. Database baru akan dibuat otomatis di VM.

## 5. Pasang sebagai service + HTTPS

Di VM:

```bash
cd /opt/pangid
sudo bash deploy/install.sh <domain>
```

`<domain>` bisa domain sendiri, atau domain gratis dari `sslip.io` yang otomatis mengarah ke IP:

```bash
# contoh; ganti dengan IP VM-mu
sudo bash deploy/install.sh 140.238.12.34.sslip.io
```

Script akan:

- memasang Caddy (HTTPS otomatis dari Let's Encrypt),
- membuat user `pangid`,
- memasang systemd service dengan `PANGID_HOST=0.0.0.0` dan `PANGID_TRUST_PROXY=1`,
- mengaktifkan firewall hanya untuk 22/80/443,
- menjalankan aplikasi di `127.0.0.1:8000` di belakang Caddy.

Cek:

```bash
systemctl status pangid caddy
curl -s http://127.0.0.1:8000/api/health
```

Kalau Caddy gagal membuat sertifikat, pastikan domain `sslip.io` mengarah ke IP VM dan port 80/443 terbuka di security list Oracle.

## 6. Atur password lewat tunnel SSH

Sebelum dipakai dari internet, buka tunnel dari laptop:

```bash
ssh -L 8000:127.0.0.1:8000 ubuntu@<IP-VM>
```

Biarkan terminal itu terbuka, lalu buka <http://127.0.0.1:8000> di browser laptop. Permintaan ini masuk sebagai pemilik lokal (tanpa header proxy), jadi kamu bisa:

1. **Settings → Keamanan → atur password** (minimal 8 karakter).
2. **Settings → Jaringan** → aktifkan akses LAN bila mau.

Tutup tunnel setelah selesai.

## 7. Pilih AI: Gemini gratis atau Ollama lokal

### Gemini (paling ringan, tanpa RAM tambahan)

1. Buka <https://aistudio.google.com/apikey>, buat API key gratis.
2. Di PANGID AI: **Settings → AI & Model**.
3. Pilih provider **Google Gemini**, tempel API key, klik **Simpan kunci** lalu **Simpan provider**.
4. Klik **Uji kunci** untuk memastikan kuota dan koneksi bekerja.

Catatan: Gemini mengirim isi percakapan ke Google, dan isi free tier dipakai Google untuk meningkatkan produknya. Default aplikasi sekarang `gemini-3.5-flash-lite` — model 2.5 dibatasi untuk pengguna lama dan bisa gagal 404 di project baru, dan sejak 1 Desember 2026 `gemini-2.5-flash` dialihkan Google ke model ini. Kuota gratis per November 2026: Flash-Lite sekitar 10–15 permintaan/menit dan 500/hari, sedangkan `gemini-3.8-flash` hanya sekitar 20/hari. Kuota dihitung per project (bukan per API key) dan tampil di <https://aistudio.google.com/rate-limit>. Kalau butuh tanpa batas harian, pakai Ollama di VM 2 OCPU.

### Ollama lokal (data tetap di VM)

Di VM:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull gemma3:1b
ollama pull qwen2.5:1.5b
```

Lalu di **Settings → AI & Model**, pilih **Ollama lokal**, pilih model, dan simpan. Di VM 2 OCPU, jawaban model 1B terasa lambat tetapi berjalan. Kalau RAM VM hanya 1 GB (AMD micro), lewati Ollama dan pakai Gemini.

## 8. Login pertama dari internet

1. Buka `https://<domain>`.
2. Masukkan password.
3. Perangkat baru akan berstatus **menunggu persetujuan**. Setujui dengan salah satu cara:

**Lewat tunnel** — buka `http://127.0.0.1:8000`, lalu **Settings → Keamanan → Setujui**.

**Lewat terminal VM**:

```bash
cd /opt/pangid
sudo -u pangid python3 scripts/approve_device.py list
sudo -u pangid python3 scripts/approve_device.py approve <device_id>
```

4. Login lagi dari browser; sesi sekarang aktif dan cookie memakai `Secure` karena HTTPS.

## 9. Perawatan

```bash
# log
tail -f /opt/pangid/logs/pangid.log

# restart setelah update
cd /opt/pangid && git pull
sudo systemctl restart pangid

# daftar backup (harian otomatis + manual)
sudo -u pangid python3 scripts/restore.py list

# pulihkan dari berkas backup (aplikasi boleh tetap jalan)
sudo -u pangid python3 scripts/restore.py restore \
  /opt/pangid/data/backups/pangid_20261128-010000_otomatis.db

# salinan tar seluruh data, untuk pindah server
sudo tar czf ~/pangid-backup-$(date +%F).tgz -C /opt/pangid data
```

- Database, dokumen, backup, dan kunci Gemini ada di `/opt/pangid/data/`. Itu yang perlu disimpan.
- Backup harian dibuat otomatis: aplikasi memeriksa tiap jam dan menyimpan ke `data/backups/` (10 terbaru). Sebelum restore, database saat ini disalin dulu ke `pre_restore_*.db`, dan berkas backup diperiksa `integrity_check` sebelum dipakai.
- Jangan menaruh Cloudflare Tunnel atau reverse proxy lain di depan port 8000 tanpa `PANGID_TRUST_PROXY`; login bisa terlewati.
- Oracle dapat menarik kembali VM Always Free yang sangat idle selama 7 hari. Pemakaian rutin atau backup berkala tetap penting.

## Kenapa bukan Vercel?

| Kebutuhan PANGID AI | Vercel |
|---|---|
| Proses Python hidup terus | Fungsi serverless berumur pendek |
| SQLite di disk | Penyimpanan sementara, hilang saat cold start |
| Ollama lokal | Tidak tersedia |
| Streaming chat panjang | Dibatasi waktu fungsi |

Vercel hanya cocok untuk **frontend statis**. Kalau tetap ingin domain Vercel, frontend bisa di-deploy ke Vercel dan API di-proxy ke VM ini, tetapi tetap butuh VM untuk backend. Untuk aplikasi ini, langsung memakai domain VM lebih sederhana.

## Alternatif gratis lain (dengan catatan)

Ringkasan per November 2026. Hanya **VM/container yang hidup terus dengan disk permanen** yang benar-benar aman untuk SQLite; sisanya cocok untuk mencoba, bukan untuk data jangka panjang.

| Opsi | Yang gratis | Tidur? | Disk tetap? | Catatan |
|---|---|---|---|---|
| **Oracle Cloud Always Free** | VM ARM 2 OCPU/12 GB, 200 GB disk | Tidak | Ya | Pilihan utama; perlu kartu untuk verifikasi |
| **Google Cloud e2-micro** | 1 VM 1 GB di `us-west1`/`us-central1`/`us-east1` | Tidak | Ya (30 GB) | IP publik eksternal tetap ditagih (~$3/bulan); Ollama tidak muat |
| **Waifly** | 300 MB RAM, 1 GB disk, 24/7 | Tidak | Ya | Tanpa root/SSH; cukup untuk Python + SQLite + Gemini, bukan Ollama |
| **Hugging Face Spaces (Docker)** | 2 vCPU, 16 GB RAM | Ya, setelah 48 jam sepi | Tidak | Space gratis bersifat publik; bagus untuk demo, bukan data pribadi |
| **Render Free** | 512 MB, 0.1 CPU, 750 jam/bulan | Ya, 15 menit; bangun ±1 menit | Tidak | Filesystem sementara → SQLite hilang saat restart; Postgres gratis kedaluwarsa 30 hari |
| **Koyeb Free** | 1 service 512 MB/0.1 vCPU | Ya, setelah 1 jam | Tidak | Sejak Feb 2026 wajib kartu ($29 pre-auth), region Frankfurt/Washington |
| **Railway Free** | Kredit $1/bulan | Tidak wajib | Tidak | Tanpa domain kustom di free; $1 tidak cukup untuk sebulan penuh |
| **PythonAnywhere Free** | 512 MB disk | Tidak | Ya | Hanya WSGI (aplikasi harus diadaptasi), internet keluar dibatasi allowlist, perlu diperpanjang tiap bulan |

Yang **sudah tidak gratis**: Heroku, Fly.io, Glitch, dan tier Hobby Koyeb tanpa kartu.

### Tanpa akun cloud: komputer sendiri + Cloudflare Tunnel

Kalau tidak mau bikin akun Oracle, jalankan PANGID AI di PC yang menyala terus (atau mini PC/Raspberry Pi) dan buka lewat Cloudflare Tunnel. Gratis, tanpa kartu, dan Ollama jalan penuh.

```bash
# di komputer yang menjalankan PANGID AI
cloudflared tunnel --url http://127.0.0.1:8000
```

Atau dengan domain sendiri: `cloudflared tunnel login`, buat tunnel permanen, lalu arahkan ke `http://127.0.0.1:8000`.

Syaratnya:

- Jalankan aplikasi dengan `PANGID_TRUST_PROXY=1` agar IP klien dibaca dari `X-Forwarded-For` dan cookie sesi memakai `Secure`.
- Jangan buka port 8000 ke internet; hanya tunnel yang boleh masuk.
- Komputer harus menyala dan online. Kalau mati, situs mati.
- Alamat `trycloudflare.com` berganti setiap tunnel dijalankan ulang; domain sendiri lebih stabil.

Detail opsi tunnel ada di [DEPLOY.md](DEPLOY.md#cloudflare-tunnel-hanya-untuk-demo-pribadi).
