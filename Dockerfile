FROM odoo:18.0

USER root

# Install python3-watchdog untuk mendukung auto-reload (--dev=reload) saat development
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-watchdog \
    && rm -rf /var/lib/apt/lists/*

USER odoo
