#!/bin/sh
set -e

mkdir -p /app/logs

# Wait for PostgreSQL if configured
if [ "$DATABASE_TYPE" = "postgres" ] && [ -n "$POSTGRES_HOST" ]; then
    echo "Waiting for PostgreSQL at $POSTGRES_HOST:${POSTGRES_PORT:-5432}..."
    while ! python -c "
import socket, sys
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.0)
    s.connect(('$POSTGRES_HOST', int('${POSTGRES_PORT:-5432}')))
    s.close()
    sys.exit(0)
except Exception:
    sys.exit(1)
" 2>/dev/null; do
        echo "PostgreSQL is unavailable - sleeping 1s"
        sleep 1
    done
    echo "PostgreSQL is up and accepting connections!"
fi

# Wait for Redis if configured
if [ -n "$REDIS_HOST" ]; then
    echo "Waiting for Redis at $REDIS_HOST:${REDIS_PORT:-6379}..."
    while ! python -c "
import socket, sys
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.0)
    s.connect(('$REDIS_HOST', int('${REDIS_PORT:-6379}')))
    s.close()
    sys.exit(0)
except Exception:
    sys.exit(1)
" 2>/dev/null; do
        echo "Redis is unavailable - sleeping 1s"
        sleep 1
    done
    echo "Redis is up and accepting connections!"
fi

# Apply database migrations if requested or by default in web service
if [ "$RUN_MIGRATIONS" = "true" ] || [ "$RUN_MIGRATIONS" = "1" ]; then
    echo "Applying database migrations..."
    python manage.py migrate --noinput
fi

# Collect static files if requested
if [ "$RUN_COLLECTSTATIC" = "true" ] || [ "$RUN_COLLECTSTATIC" = "1" ]; then
    echo "Collecting static files..."
    python manage.py collectstatic --noinput --clear
fi

echo "Starting application: $@"
exec "$@"
