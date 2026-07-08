#!/bin/bash
set -e

cd /app

echo "[entrypoint] TestHub container starting..."

wait_for_service() {
    local host="$1"
    local port="$2"
    local name="$3"
    local retries="${4:-60}"

    echo "[entrypoint] Waiting for ${name} at ${host}:${port}..."
    for i in $(seq 1 "$retries"); do
        if nc -z "$host" "$port" 2>/dev/null; then
            echo "[entrypoint] ${name} is ready."
            return 0
        fi
        sleep 2
    done
    echo "[entrypoint] ERROR: ${name} not available after $((retries * 2))s"
    return 1
}

# Wait for external or bundled MySQL / Redis when configured
if [ -n "${DB_HOST}" ] && [ "${DB_HOST}" != "127.0.0.1" ] && [ "${DB_HOST}" != "localhost" ]; then
    wait_for_service "${DB_HOST}" "${DB_PORT:-3306}" "MySQL"
fi

if [ -n "${REDIS_URL}" ]; then
    REDIS_HOST=$(python - <<'PY'
import os
from urllib.parse import urlparse
url = os.environ.get("REDIS_URL", "")
if url:
    p = urlparse(url)
    print(p.hostname or "127.0.0.1")
PY
)
    REDIS_PORT=$(python - <<'PY'
import os
from urllib.parse import urlparse
url = os.environ.get("REDIS_URL", "")
if url:
    p = urlparse(url)
    print(p.port or 6379)
PY
)
    if [ "${REDIS_HOST}" != "127.0.0.1" ] && [ "${REDIS_HOST}" != "localhost" ]; then
        wait_for_service "${REDIS_HOST}" "${REDIS_PORT}" "Redis"
    fi
fi

# Bundled compose services use service names mysql / redis
if [ "${DB_HOST}" = "mysql" ]; then
    wait_for_service "mysql" "${DB_PORT:-3306}" "MySQL"
fi
if echo "${REDIS_URL}" | grep -q '@redis:' || echo "${REDIS_URL}" | grep -q '://redis:'; then
    wait_for_service "redis" "6379" "Redis"
fi

echo "[entrypoint] Running database migrations..."
python manage.py migrate --noinput

echo "[entrypoint] Collecting static files..."
python manage.py collectstatic --noinput || true

# Optional: refresh webdriver cache on startup (non-blocking)
if [ "${REFRESH_WEBDRIVERS_ON_START:-false}" = "true" ]; then
    echo "[entrypoint] Refreshing WebDriver cache..."
    python manage.py download_webdrivers --browsers chrome || true
fi

echo "[entrypoint] Environment check:"
java -version 2>&1 | head -1 || echo "  Java: NOT FOUND"
/app/allure/bin/allure --version 2>/dev/null || echo "  Allure: NOT FOUND"
google-chrome-stable --version 2>/dev/null || echo "  Chrome: NOT FOUND"
git --version 2>/dev/null || echo "  Git: NOT FOUND"

echo "[entrypoint] Starting services: $*"
exec "$@"
