# Deploy PANGID AI

PANGID AI adalah **satu proses Python Standard Library** yang menyajikan frontend
statis + API JSON, memakai SQLite di `data/`, dan memanggil Ollama di
`http://127.0.0.1:11434`. Tidak ada server web, container, atau dependency
pihak ketiga yang wajib.

Default server hanya mendengarkan di `127.0.0.1:8000`. Ada tiga cara
menjalankannya, dari yang paling aman.

> **Gratis dan publik?** Vercel tidak bisa menjalankan backend Python + SQLite +
> Ollama ini. Ikuti panduan **[DEPLOY-FREE.md](DEPLOY-FREE.md)** untuk Oracle
> Cloud Always Free (VM ARM 2 OCPU/12 GB, disk 200 GB) dengan HTTPS otomatis,
> Ollama lokal, atau Gemini gratis.

## 1. Laptop sendiri (default)

```powershell
Set-Location "$HOME\PANGID-AI"
.\start.ps1          # atau: python main.py
```

Buka <http://127.0.0.1:8000>. Data ada di `data/`, log di `logs/`.

Agar otomatis jalan saat login Windows:

```powershell
$action  = New-ScheduledTaskAction -Execute "pythonw.exe" -Argument "main.py" -WorkingDirectory "$HOME\PANGID-AI"
$trigger = New-ScheduledTaskTrigger -AtLogOn
Register-ScheduledTask -TaskName "PANGID AI" -Action $action -Trigger $trigger -RunLevel Limited
```

`pythonw.exe` menjalankan tanpa jendela konsol; log tetap ditulis ke `logs/`.
Hentikan dengan `Stop-ScheduledTask -TaskName "PANGID AI"` atau lewat Task
Manager. `Ctrl+C` hanya berlaku saat dijalankan di terminal.

## 2. Akses dari HP di Wi-Fi yang sama (LAN)

Server tetap di laptop, HP terhubung langsung — bukan lewat proxy.

1. **Settings → Keamanan → atur password.** Tanpa password, LAN tidak mau aktif.
2. **Settings → Jaringan → centang "Izinkan akses dari perangkat di Wi-Fi yang sama" → Simpan.**
3. Restart aplikasi (`Ctrl+C`, lalu `python main.py`). Banner akan menampilkan
   `HP / LAN : http://<IP-laptop>:8000`.
4. Izinkan port 8000 di Windows Firewall saat diminta (jaringan Private saja).
5. Di HP: buka alamat itu, login dengan password, lalu setujui perangkatnya di
   **Settings → Keamanan** pada laptop.

Catatan keamanan: koneksi masih HTTP biasa. Gunakan hanya di Wi-Fi tepercaya.
Hanya alamat di jaringan lokal yang bisa menghubungi laptop; router tidak
meneruskan port ini ke internet kecuali kamu mengaturnya sendiri.

## 3. VPS Linux (publik, tanpa proxy)

Cocok kalau ingin bisa diakses dari mana saja. Server Linux, Python 3.11+.

```bash
sudo apt install -y python3 python3-venv
# Ollama (opsional tapi hampir wajib: tanpa Ollama tidak ada model lokal)
curl -fsSL https://ollama.com/install.sh | sh
ollama pull gemma3:1b

# salin folder proyek ke server, mis. /opt/pangid
cd /opt/pangid
python3 -m venv .venv && . .venv/bin/activate
python main.py        # uji dulu di terminal, lalu Ctrl+C
```

Aktifkan sebagai service:

```ini
# /etc/systemd/system/pangid.service
[Unit]
Description=PANGID AI
After=network.target ollama.service

[Service]
WorkingDirectory=/opt/pangid
ExecStart=/opt/pangid/.venv/bin/python main.py
Restart=on-failure
User=pangid

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pangid
sudo systemctl status pangid
```

Akses pertama masih loopback, jadi pakai terowongan SSH dari komputermu:

```bash
ssh -L 8000:127.0.0.1:8000 user@IP-VPS
```

Buka <http://127.0.0.1:8000> di browser lokal, atur **password**, lalu aktifkan
**Settings → Jaringan**. Restart service (`sudo systemctl restart pangid`) agar
server bind ke `0.0.0.0:8000`. Setelah itu baru buka port 8000 di firewall:

```bash
sudo ufw allow 8000/tcp
```

Buka `http://<IP-VPS>:8000`, login, setujui perangkat.

**Reverse proxy harus memakai `PANGID_TRUST_PROXY=1`.** Deteksi "pemilik
lokal" memakai alamat peer socket: kalau proxy yang menghubungi, peer-nya
`127.0.0.1`, sehingga aplikasi bisa menganggap semua permintaan datang dari
pemilik dan **melewati login**. Dengan `PANGID_TRUST_PROXY=1`, aplikasi membaca
`X-Forwarded-For` dari proxy dan tetap mewajibkan login untuk perangkat remote.
Syaratnya: port aplikasi (8000) **tidak boleh** bisa dihubungi langsung dari
internet, karena siapa pun yang bisa menembaknya bisa memalsukan header.
Contoh lengkap ada di [DEPLOY-FREE.md](DEPLOY-FREE.md).

Konsekuensinya belum ada HTTPS. Untuk data pribadi, opsi 1 dan 2 lebih aman
daripada VPS publik tanpa TLS.

### Cloudflare Tunnel (hanya untuk demo pribadi)

`cloudflared tunnel --url http://127.0.0.1:8000` membuat URL publik. Tunnel ini
juga harus memakai `PANGID_TRUST_PROXY=1` dan port 8000 harus tertutup dari luar;
lebih aman memakai Caddy + domain seperti di [DEPLOY-FREE.md](DEPLOY-FREE.md).

## Data, backup, dan update

- Semua state ada di `data/`: `pangid.db`, `documents/`, `backups/`,
  `secrets/`. Salin folder itu untuk memindahkan instalasi.
- Backup manual: **Settings → Backup** (atau `scripts/backup.ps1`).
- Restore dari terminal: `python scripts/restore.py list` menampilkan isi `data/backups/`, lalu `python scripts/restore.py restore data/backups/<nama-file>.db`.
- Update kode: hentikan service, ganti file proyek (kecuali `data/`), jalankan
  lagi. Skema database dimigrasi otomatis saat start.
- Variabel lingkungan opsional: `PANGID_PORT`, `PANGID_MODEL`,
  `PANGID_OLLAMA_URL`, `PANGID_NUM_CTX`.
- Platform hosting dapat memakai `SERVER_PORT` atau `PORT` untuk port.
  Untuk menerima lalu lintas container/proxy, set `PANGID_HOST=0.0.0.0`.

## Checklist sebelum dipakai orang lain

- [ ] Password perangkat sudah diatur.
- [ ] `Settings → AI & Model` menampilkan model Ollama yang benar-benar terpasang.
- [ ] Backup pertama dibuat dan diunduh ke tempat lain.
- [ ] Akses hanya lewat jaringan yang dipercaya, atau VPS dengan firewall ketat.
- [ ] Tidak ada reverse proxy/tunnel di depan aplikasi tanpa penyesuaian auth.
