.PHONY: help setup build up down restart logs ps stats tools-up tools-down tunnel-up tunnel-down tunnel-logs init-db upgrade upgrade-all shell psql backup-db

-include .env
export

DB_NAME ?= corp_dev
ALL_MODULES := corp_base,corp_purchase_request,corp_asset_management,corp_hr_custom
MODULE ?= corp_base

help:
	@echo "Odoo 18 Corporate Suite - Perintah Development (MX Linux / 8GB RAM)"
	@echo ""
	@echo "  make setup                  Salin .env.example -> .env & buat folder backups"
	@echo "  make build                  Build image Odoo 18 dev (dengan watchdog)"
	@echo "  make up                     Jalankan Odoo + PostgreSQL 16 (hemat RAM)"
	@echo "  make down                   Hentikan seluruh container"
	@echo "  make restart                Restart container Odoo"
	@echo "  make logs                   Pantau log Odoo secara realtime"
	@echo "  make stats                  Cek konsumsi RAM & CPU container"
	@echo "  make tools-up               Nyalakan Adminer (port 8080) saat dibutuhkan"
	@echo "  make tools-down             Matikan Adminer untuk hemat RAM"
	@echo "  make tunnel-up              Aktifkan Cloudflare Tunnel (mode publik aman)"
	@echo "  make tunnel-down            Matikan Cloudflare Tunnel & kembali ke mode dev lokal"
	@echo "  make tunnel-logs            Pantau log Cloudflare Tunnel"
	@echo "  make init-db                Buat DB $(DB_NAME) & install 4 modul custom"
	@echo "  make upgrade MODULE=<nama>  Upgrade modul tertentu (default: corp_base)"
	@echo "  make upgrade-all            Upgrade semua 4 modul custom"
	@echo "  make shell                  Buka Odoo Python shell"
	@echo "  make psql                   Masuk ke PostgreSQL CLI"
	@echo "  make backup-db              Backup database ke ./backups/"

setup:
	@test -f .env || cp .env.example .env
	@test -f config/odoo.conf || cp config/odoo.conf.example config/odoo.conf
	@test -f config/odoo.tunnel.conf || cp config/odoo.tunnel.conf.example config/odoo.tunnel.conf
	@mkdir -p backups
	@echo "Setup selesai. Silakan cek .env & config/odoo.conf lalu jalankan: make up"

build:
	docker compose build

up:
	docker compose up -d --build

down:
	docker compose --profile tools --profile tunnel down

restart:
	docker compose restart odoo

logs:
	docker compose logs -f --tail=100 odoo

ps:
	docker compose ps

stats:
	docker stats --no-stream

tools-up:
	docker compose --profile tools up -d adminer
	@echo "Adminer berjalan di http://localhost:$${ADMINER_PORT:-8080}"

tools-down:
	docker compose --profile tools stop adminer
	docker compose --profile tools rm -f adminer

tunnel-up:
	@if [ -z "$$CLOUDFLARE_TUNNEL_TOKEN" ]; then \
		echo "ERROR: CLOUDFLARE_TUNNEL_TOKEN belum diisi di file .env"; \
		exit 1; \
	fi
	ODOO_CONF_FILE=./config/odoo.tunnel.conf docker compose -f docker-compose.yml -f docker-compose.tunnel.yml --profile tunnel up -d --build db odoo cloudflared
	@echo "Cloudflare Tunnel aktif (mode aman tanpa --dev, config/odoo.tunnel.conf: proxy_mode=True, list_db=False)."

tunnel-down:
	docker compose --profile tunnel stop cloudflared
	docker compose --profile tunnel rm -f cloudflared
	ODOO_CONF_FILE=./config/odoo.conf docker compose up -d odoo
	@echo "Cloudflare Tunnel dimatikan. Odoo kembali ke mode dev lokal (config/odoo.conf)."

tunnel-logs:
	docker compose --profile tunnel logs -f --tail=100 cloudflared

init-db:
	docker compose exec odoo odoo -d $(DB_NAME) -i $(ALL_MODULES) --without-demo=all --stop-after-init
	docker compose restart odoo
	@echo "Database $(DB_NAME) siap dengan 4 modul Corporate Suite terpasang!"

upgrade:
	docker compose exec odoo odoo -d $(DB_NAME) -u $(MODULE) --stop-after-init
	docker compose restart odoo

upgrade-all:
	docker compose exec odoo odoo -d $(DB_NAME) -u $(ALL_MODULES) --stop-after-init
	docker compose restart odoo

shell:
	docker compose exec odoo odoo shell -d $(DB_NAME)

psql:
	docker compose exec db psql -U $${POSTGRES_USER:-odoo} -d $(DB_NAME)

backup-db:
	@mkdir -p backups
	docker compose exec -T db pg_dump -U $${POSTGRES_USER:-odoo} -Fc $(DB_NAME) > backups/$(DB_NAME)_$$(date +%Y%m%d_%H%M%S).dump
	@echo "Backup tersimpan di folder backups/"
