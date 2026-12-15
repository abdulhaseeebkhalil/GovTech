#!/usr/bin/env bash
# ============================================================================
# GovTech RAGBot — build & (re)start ON THE SERVER (Ubuntu 24.04).
# Run as root AFTER the code has been synced to /opt/govtech-ragbot:
#   sudo bash /opt/govtech-ragbot/deploy/build-server.sh
# Idempotent: safe to re-run for every update.
# ============================================================================
set -euo pipefail

APP_DIR=/opt/govtech-ragbot
APP_USER=govtech
VENV="$APP_DIR/venv"
SITE=govtechpmru.kpdata.gov.pk

as_user() { sudo -u "$APP_USER" "$@"; }

echo "== [1/7] Fixing ownership =="
chown -R "$APP_USER":"$APP_USER" "$APP_DIR"

echo "== [2/7] Python virtual environment =="
if [ ! -x "$VENV/bin/python" ]; then
  as_user python3 -m venv "$VENV"
fi
as_user "$VENV/bin/pip" install --upgrade pip wheel

echo "== [3/7] CPU-only PyTorch (server has no GPU) =="
as_user "$VENV/bin/pip" install --index-url https://download.pytorch.org/whl/cpu torch

echo "== [4/7] Backend requirements =="
as_user "$VENV/bin/pip" install -r "$APP_DIR/backend/requirements.txt"

echo "== [5/7] spaCy language model =="
as_user "$VENV/bin/python" -m spacy download en_core_web_sm

echo "== [6/7] Frontend production build =="
cd "$APP_DIR/frontend"
as_user npm ci
as_user npm run build
[ -f "$APP_DIR/frontend/dist/index.html" ] || { echo "Frontend build failed (no dist/index.html)"; exit 1; }

echo "== [7/7] Installing systemd + nginx config, then restarting =="
if [ ! -f "$APP_DIR/backend/.env" ]; then
  echo "WARNING: $APP_DIR/backend/.env is missing — create it from deploy/backend.env.example before starting."
fi

install -m 0644 "$APP_DIR/deploy/govtech-backend.service" /etc/systemd/system/govtech-backend.service
systemctl daemon-reload
systemctl enable govtech-backend

install -m 0644 "$APP_DIR/deploy/nginx-govtech.conf" "/etc/nginx/sites-available/$SITE"
ln -sf "/etc/nginx/sites-available/$SITE" "/etc/nginx/sites-enabled/$SITE"
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

systemctl restart govtech-backend
echo
echo "Done. Check status:  systemctl status govtech-backend --no-pager"
echo "Health check:        curl -s http://127.0.0.1:8000/health"
