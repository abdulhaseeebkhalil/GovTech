#!/usr/bin/env bash
# ============================================================================
# GovTech RAGBot — ONE-TIME production server preparation (Ubuntu 24.04 LTS)
# Run ON THE MAIN SERVER as root (via the jump host):
#   sudo bash /opt/govtech-ragbot/deploy/setup-server.sh
# Idempotent: safe to re-run.
# ============================================================================
set -euo pipefail

APP_DIR=/opt/govtech-ragbot
APP_USER=govtech
LOG_DIR=/var/log/govtech

echo "== [1/5] Installing OS packages =="
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y \
  python3-venv python3-pip python3-dev build-essential \
  rsync nginx curl ca-certificates gnupg ufw

echo "== [2/5] Installing Node.js 20 LTS (for the frontend build) =="
if ! command -v node >/dev/null 2>&1; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y nodejs
fi

echo "== [3/5] Creating service user and directories =="
if ! id -u "$APP_USER" >/dev/null 2>&1; then
  useradd --system --create-home --shell /usr/sbin/nologin "$APP_USER"
fi
mkdir -p "$APP_DIR" "$LOG_DIR"
chown -R "$APP_USER":"$APP_USER" "$APP_DIR" "$LOG_DIR"

echo "== [4/5] Firewall (only if ufw is active) =="
if ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw allow 'Nginx Full' || true
else
  echo "   ufw inactive; skipping (do not alter org firewall rules)."
fi

echo "== [5/5] Enabling nginx =="
systemctl enable --now nginx

echo
echo "Base environment ready:"
python3 --version || true
node --version    || true
nginx -v          || true
