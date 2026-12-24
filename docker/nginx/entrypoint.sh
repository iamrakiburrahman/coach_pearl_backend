#!/bin/sh
set -e

DOMAIN="${DOMAIN_NAME:-localhost}"
CERT_DIR="/etc/letsencrypt/live/${DOMAIN}"

echo "Configuring Nginx for domain: ${DOMAIN}"

# Ensure ACME challenge and cert directories exist
mkdir -p /var/www/certbot
mkdir -p "$CERT_DIR"

# If certificate does not exist, create a temporary self-signed certificate
# so Nginx can start successfully and allow Certbot to complete the HTTP-01 challenge.
if [ ! -f "$CERT_DIR/fullchain.pem" ] || [ ! -f "$CERT_DIR/privkey.pem" ]; then
    echo "No SSL certificate found for ${DOMAIN}. Generating temporary self-signed certificate..."
    openssl req -x509 -nodes -newkey rsa:2048 -days 1 \
        -keyout "$CERT_DIR/privkey.pem" \
        -out "$CERT_DIR/fullchain.pem" \
        -subj "/CN=${DOMAIN}" 2>/dev/null
    touch "$CERT_DIR/.dummy_cert"
    echo "Temporary certificate created."
fi

# Substitute DOMAIN_NAME and DASHBOARD_DOMAIN in template
mkdir -p /etc/nginx/conf.d
envsubst '${DOMAIN_NAME} ${DASHBOARD_DOMAIN}' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf

echo "Nginx configuration generated successfully."

# Start background certificate reload watcher
(
    sleep 3
    LAST_HASH=""
    if [ -f "$CERT_DIR/fullchain.pem" ]; then
        LAST_HASH=$(md5sum "$CERT_DIR/fullchain.pem" 2>/dev/null | awk '{print $1}')
    fi

    while true; do
        sleep 10
        if [ -f "$CERT_DIR/fullchain.pem" ]; then
            CURRENT_HASH=$(md5sum "$CERT_DIR/fullchain.pem" 2>/dev/null | awk '{print $1}')
            if [ -n "$LAST_HASH" ] && [ "$CURRENT_HASH" != "$LAST_HASH" ]; then
                echo "SSL Certificate file change detected for ${DOMAIN}. Reloading Nginx configuration..."
                nginx -s reload || true
            fi
            LAST_HASH="$CURRENT_HASH"
        fi
    done
) &

# Start Nginx
exec "$@"
