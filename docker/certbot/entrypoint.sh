#!/bin/sh
set -e

DOMAIN="${DOMAIN_NAME:-}"
EMAIL="${CERTBOT_EMAIL:-}"
STAGING="${CERTBOT_STAGING:-0}"

echo "Starting Certbot service for domain: ${DOMAIN}"

# Function to check if certificate is real (issued by Let's Encrypt with renewal config)
has_valid_real_cert() {
    # If renewal config doesn't exist, it's NOT a real Certbot cert
    if [ ! -f "/etc/letsencrypt/renewal/${DOMAIN}.conf" ]; then
        return 1
    fi
    # If marker file .dummy_cert exists, it is a dummy cert
    if [ -f "/etc/letsencrypt/live/${DOMAIN}/.dummy_cert" ]; then
        return 1
    fi
    # Check if fullchain.pem exists
    if [ ! -f "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" ]; then
        return 1
    fi
    return 0 # Valid real certificate exists
}

# Initial certificate request if domain and email are defined
if [ -n "$DOMAIN" ] && [ "$DOMAIN" != "localhost" ] && [ -n "$EMAIL" ]; then
    if ! has_valid_real_cert; then
        echo "No valid Let's Encrypt certificate found for ${DOMAIN} (or dummy cert detected)."
        echo "Waiting for Nginx to start and listen on port 80..."
        sleep 5

        STAGING_FLAG=""
        if [ "$STAGING" = "1" ] || [ "$STAGING" = "true" ]; then
            echo "Using Let's Encrypt STAGING environment (testing mode)..."
            STAGING_FLAG="--staging"
        else
            echo "Using Let's Encrypt PRODUCTION environment..."
        fi

        DOMAINS_ARGS=""
        for d in $(echo "$DOMAIN" | tr ',' ' '); do
            DOMAINS_ARGS="$DOMAINS_ARGS -d $d"
        done

        # Clean up dummy cert files so certbot doesn't create ${DOMAIN}-0001 directory
        echo "Cleaning up temporary dummy certificate files before requesting Let's Encrypt certificate..."
        rm -rf "/etc/letsencrypt/live/${DOMAIN}" "/etc/letsencrypt/archive/${DOMAIN}" "/etc/letsencrypt/renewal/${DOMAIN}.conf"

        echo "Requesting SSL certificate from Let's Encrypt..."
        if certbot certonly --webroot \
            -w /var/www/certbot \
            $STAGING_FLAG \
            --email "$EMAIL" \
            $DOMAINS_ARGS \
            --rsa-key-size 4096 \
            --agree-tos \
            --no-eff-email \
            --non-interactive; then
            echo "============================================================"
            echo "✅ Successfully obtained real SSL certificate for ${DOMAIN}!"
            echo "   Nginx will automatically reload with the new certificate."
            echo "============================================================"
        else
            echo "❌ Certificate request failed. Restoring temporary cert so Nginx stays alive..."
            mkdir -p "/etc/letsencrypt/live/${DOMAIN}"
            if command -v openssl >/dev/null 2>&1; then
                openssl req -x509 -nodes -newkey rsa:2048 -days 1 \
                    -keyout "/etc/letsencrypt/live/${DOMAIN}/privkey.pem" \
                    -out "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" \
                    -subj "/CN=${DOMAIN}" 2>/dev/null || true
            fi
            echo "Will retry renewal in background loop."
        fi
    else
        echo "✅ Valid Let's Encrypt certificate already present for ${DOMAIN}."
    fi
else
    echo "ℹ️  DOMAIN_NAME or CERTBOT_EMAIL not specified or set to localhost. Automatic generation skipped."
fi

# Periodic renewal loop
echo "Starting automatic certificate renewal loop (runs every 12 hours)..."
trap exit TERM
while :; do
    certbot renew --webroot -w /var/www/certbot --quiet || true
    sleep 12h & wait ${!}
done
