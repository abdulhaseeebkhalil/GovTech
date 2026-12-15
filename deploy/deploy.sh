#!/usr/bin/env bash
# ============================================================================
# GovTech RAGBot — push code from the LOCAL machine to the production server
# through the organization jump host, then build & restart remotely.
#
# Prereqs: connected to the org VPN and SSH to the jump host works.
# Run from the repo root:   bash deploy/deploy.sh
# The server-side backend/.env is NEVER overwritten by this script.
# ============================================================================
set -euo pipefail

JUMP_USER=jumper
JUMP_HOST=175.107.63.84
TARGET_USER=kpaidc
TARGET_HOST=172.16.104.135
APP_DIR=/opt/govtech-ragbot
STAGE='~/govtech-staging'

SSH_COMMON="-o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30"
RSYNC_SSH="ssh -J ${JUMP_USER}@${JUMP_HOST} ${SSH_COMMON}"
TARGET="${TARGET_USER}@${TARGET_HOST}"
remote() { ssh -t -J "${JUMP_USER}@${JUMP_HOST}" ${SSH_COMMON} "$TARGET" "$@"; }

EXCLUDES=(
  --exclude '.git/'
  --exclude 'node_modules/'
  --exclude 'frontend/node_modules/'
  --exclude 'frontend/dist/'
  --exclude '.venv/'
  --exclude 'venv/'
  --exclude 'dist/'
  --exclude '__pycache__/'
  --exclude '*.pyc'
  --exclude 'logs/'
  --exclude '.env'
  --exclude 'backend/.env'
)

echo "==> [1/3] Uploading project to staging ($STAGE)"
rsync -avz --delete -e "${RSYNC_SSH}" "${EXCLUDES[@]}" ./ "$TARGET:$STAGE/"

echo "==> [2/3] Installing into $APP_DIR (via sudo)"
remote "sudo mkdir -p $APP_DIR && sudo rsync -a --delete \
  --exclude 'venv/' --exclude '.venv/' \
  --exclude 'node_modules/' --exclude 'frontend/node_modules/' \
  --exclude 'frontend/dist/' \
  --exclude '.env' --exclude 'backend/.env' \
  --filter 'P /qdrant_data/***' \
  $STAGE/ $APP_DIR/ && sudo chown -R govtech:govtech $APP_DIR"

echo "==> [3/3] Remote build + restart"
remote "sudo bash $APP_DIR/deploy/build-server.sh"

echo
echo "==> Server-side health check"
remote "curl -s -o /dev/null -w 'backend /health -> HTTP %{http_code}\n' http://127.0.0.1:8000/health || true"
echo "Deploy finished. Public check: https://govtechpmru.kpdata.gov.pk/health"
