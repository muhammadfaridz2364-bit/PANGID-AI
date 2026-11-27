#!/usr/bin/env bash
# Pasang PANGID AI di Ubuntu (Oracle Cloud Always Free / VPS lain).
# Jalankan dari folder proyek: sudo bash deploy/install.sh <domain>
set -euo pipefail

DOMAIN="${1:-}"
if [[ -z "$DOMAIN" ]]; then
  echo "Pemakaian: sudo bash deploy/install.sh <domain-atau-IP.sslip.io>" >&2
  exit 1
fi
if [[ $EUID -ne 0 ]]; then
  echo "Jalankan dengan sudo." >&2
  exit 1
fi

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="pangid"

echo "==> Memasang paket dasar"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y \
  python3 ca-certificates curl gnupg ufw debian-keyring debian-archive-keyring apt-transport-https

if ! command -v caddy >/dev/null 2>&1; then
  echo "==> Memasang Caddy"
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y caddy
fi

echo "==> Menyiapkan pengguna dan folder data"
if ! id -u "$APP_USER" >/dev/null 2>&1; then
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi
mkdir -p "$APP_DIR/data" "$APP_DIR/logs" "$APP_DIR/temp"
chown -R "$APP_USER:$APP_USER" "$APP_DIR/data" "$APP_DIR/logs" "$APP_DIR/temp"
chmod 750 "$APP_DIR/data" "$APP_DIR/logs" "$APP_DIR/temp"

echo "==> Memasang systemd service"
sed "s#/opt/pangid#$APP_DIR#g" "$APP_DIR/deploy/pangid.service" \
  > /etc/systemd/system/pangid.service
systemctl daemon-reload
systemctl enable pangid

echo "==> Memasang Caddyfile untuk $DOMAIN"
if [[ -f /etc/caddy/Caddyfile ]]; then
  cp /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.bak.$(date +%Y%m%d%H%M%S)"
fi
sed "s#__DOMAIN__#$DOMAIN#g" "$APP_DIR/deploy/Caddyfile" > /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile

echo "==> Firewall: 22, 80, 443 saja (port 8000 tidak dibuka)"
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "==> Menjalankan layanan"
systemctl restart pangid
systemctl enable --now caddy
systemctl reload caddy || systemctl restart caddy

echo
echo "Selesai."
echo "URL publik : https://$DOMAIN"
echo "Cek status: systemctl status pangid caddy"
echo "Log aplikasi: tail -f $APP_DIR/logs/pangid.log"
echo
echo "Langkah berikutnya: buka tunnel SSH, atur password, lalu login dari URL publik."
echo "  ssh -L 8000:127.0.0.1:8000 <user>@<IP-VM>"
