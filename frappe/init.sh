#!/bin/bash
set -euo pipefail

BENCH_DIR="/home/frappe/frappe-bench"
SITE_NAME="helpdesk.localhost"
READY_MARKER="${BENCH_DIR}/sites/${SITE_NAME}/.helpdesk_ready"
DB_ROOT_PASSWORD="123"
ADMIN_PASSWORD="admin"

# MariaDB 11.x client (bundled in frappe/bench:latest) enforces TLS by default,
# while mariadb:10.8 runs without TLS on the private Docker network.
cat > /home/frappe/.my.cnf <<'EOF'
[client]
ssl = 0
EOF
chmod 600 /home/frappe/.my.cnf

if [ -f "${READY_MARKER}" ]; then
    echo "[frappe-init] Ready site '${SITE_NAME}' found. Starting bench..."
    cd "${BENCH_DIR}"
    exec bench start
fi

echo "[frappe-init] Setting up Frappe v15 bench and Helpdesk..."
cd /home/frappe

if [ ! -d "${BENCH_DIR}/apps/frappe" ]; then
    bench init --skip-redis-config-generation frappe-bench --version version-15
fi

cd "${BENCH_DIR}"

# Point bench to Docker Compose sibling services instead of localhost
bench set-mariadb-host mariadb
bench set-redis-cache-host redis://redis:6379
bench set-redis-queue-host redis://redis:6379
bench set-redis-socketio-host redis://redis:6379

# Remove local redis and asset watcher processes from Procfile
sed -i '/redis/d' ./Procfile
sed -i '/watch/d' ./Procfile

# Install required dependency app (telephony) and Frappe Helpdesk
if [ ! -d "${BENCH_DIR}/apps/telephony" ]; then
    bench get-app telephony
fi
if [ ! -d "${BENCH_DIR}/apps/helpdesk" ]; then
    bench get-app helpdesk --branch main
fi

echo "[frappe-init] Creating site '${SITE_NAME}'..."
bench new-site "${SITE_NAME}" \
    --force \
    --mariadb-root-password "${DB_ROOT_PASSWORD}" \
    --admin-password "${ADMIN_PASSWORD}" \
    --mariadb-user-host-login-scope='%'

bench --site "${SITE_NAME}" install-app telephony
bench --site "${SITE_NAME}" install-app helpdesk

# Assignment scope: no outbound emails
bench --site "${SITE_NAME}" set-config mute_emails 1
bench --site "${SITE_NAME}" clear-cache
bench use "${SITE_NAME}"

touch "${READY_MARKER}"
echo "[frappe-init] Setup complete. Starting bench..."
exec bench start
