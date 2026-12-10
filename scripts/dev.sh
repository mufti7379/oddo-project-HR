#!/usr/bin/env bash
set -euo pipefail

# Helper CLI untuk menjalankan workflow development di MX Linux tanpa perlu make
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

DB_NAME="${ODOO_DB_NAME:-corp_dev}"
ALL_MODULES="corp_base,corp_purchase_request,corp_asset_management,corp_hr_custom"

case "${1:-help}" in
  setup)
    [ -f .env ] || cp .env.example .env
    [ -f config/odoo.conf ] || cp config/odoo.conf.example config/odoo.conf
    [ -f config/odoo.tunnel.conf ] || cp config/odoo.tunnel.conf.example config/odoo.tunnel.conf
    mkdir -p backups
    echo "Setup selesai. Edit .env & config/odoo.conf bila perlu, lalu jalankan: ./scripts/dev.sh up"
    ;;
  up)
    docker compose up -d --build
    echo "Odoo 18 aktif di http://localhost:${ODOO_PORT:-8069}"
    ;;
  down)
    docker compose --profile tools --profile tunnel down
    ;;
  init-db)
    docker compose exec odoo odoo -d "$DB_NAME" -i "$ALL_MODULES" --without-demo=all --stop-after-init
    docker compose restart odoo
    echo "Database $DB_NAME selesai diinisialisasi dengan 4 modul Corporate Suite."
    ;;
  upgrade)
    MOD="${2:-$ALL_MODULES}"
    docker compose exec odoo odoo -d "$DB_NAME" -u "$MOD" --stop-after-init
    docker compose restart odoo
    ;;
  tools-up)
    docker compose --profile tools up -d adminer
    echo "Adminer aktif di http://localhost:${ADMINER_PORT:-8080}"
    ;;
  tools-down)
    docker compose --profile tools stop adminer
    docker compose --profile tools rm -f adminer
    ;;
  tunnel-up)
    if [ -z "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]; then
      echo "ERROR: CLOUDFLARE_TUNNEL_TOKEN belum diisi di file .env"
      exit 1
    fi
    ODOO_CONF_FILE=./config/odoo.tunnel.conf docker compose -f docker-compose.yml -f docker-compose.tunnel.yml --profile tunnel up -d --build db odoo cloudflared
    echo "Cloudflare Tunnel aktif (mode aman tanpa --dev, proxy_mode=True, list_db=False)."
    ;;
  tunnel-down)
    docker compose --profile tunnel stop cloudflared
    docker compose --profile tunnel rm -f cloudflared
    ODOO_CONF_FILE=./config/odoo.conf docker compose up -d odoo
    echo "Cloudflare Tunnel dimatikan. Odoo kembali ke mode dev lokal."
    ;;
  tunnel-logs)
    docker compose --profile tunnel logs -f --tail=100 cloudflared
    ;;
  logs)
    docker compose logs -f --tail=100 odoo
    ;;
  stats)
    docker stats --no-stream
    ;;
  *)
    echo "Penggunaan: ./scripts/dev.sh {setup|up|down|init-db|upgrade [modul]|tools-up|tools-down|tunnel-up|tunnel-down|tunnel-logs|logs|stats}"
    ;;
esac
