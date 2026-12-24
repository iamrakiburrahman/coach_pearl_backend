#!/usr/bin/env bash
set -e

# ==============================================================================
# Coach Pearl - Automated SSL Certificate Setup Script (Certbot + Nginx)
# ==============================================================================

# Load environment variables from .env if present
if [ -f .env ]; then
    export $(grep -v '^#' .env | grep -v '^[[:space:]]*$' | xargs -d '\n')
fi

DOMAIN="${1:-$DOMAIN_NAME}"
EMAIL="${2:-$CERTBOT_EMAIL}"
STAGING="${CERTBOT_STAGING:-0}"
PRIMARY_DOMAIN=$(echo "$DOMAIN" | tr ',' ' ' | awk '{print $1}')

echo "========================================================"
echo " Coach Pearl - SSL Certificate Setup with Certbot"
echo "========================================================"

if [ -z "$DOMAIN" ] || [ "$DOMAIN" = "localhost" ]; then
    echo "❌ Error: DOMAIN_NAME is not specified."
    echo "Please set DOMAIN_NAME in your .env file, or provide it as the first argument:"
    echo "  ./setup-ssl.sh example.com admin@example.com"
    exit 1
fi

if [ -z "$EMAIL" ]; then
    echo "❌ Error: CERTBOT_EMAIL is not specified."
    echo "Please set CERTBOT_EMAIL in your .env file, or provide it as the second argument:"
    echo "  ./setup-ssl.sh example.com admin@example.com"
    exit 1
fi

echo "Domain(s): $DOMAIN"
echo "Email:     $EMAIL"
echo "Staging:   $STAGING"
echo "--------------------------------------------------------"

# Build domain flags (handles multiple comma-separated or space-separated domains)
DOMAIN_ARGS=""
for d in $(echo "$DOMAIN" | tr ',' ' '); do
    DOMAIN_ARGS="$DOMAIN_ARGS -d $d"
done

# Staging mode flag
STAGING_FLAG=""
if [ "$STAGING" = "1" ] || [ "$STAGING" = "true" ]; then
    echo "ℹ️  Using Let's Encrypt STAGING server (testing mode)..."
    STAGING_FLAG="--staging"
fi

echo "1. Ensuring Nginx is running..."
docker compose up -d nginx

echo "2. Cleaning up any dummy certificates..."
docker compose exec -T nginx rm -rf "/etc/letsencrypt/live/${PRIMARY_DOMAIN}" "/etc/letsencrypt/archive/${PRIMARY_DOMAIN}" "/etc/letsencrypt/renewal/${PRIMARY_DOMAIN}.conf" 2>/dev/null || true

echo "3. Requesting SSL certificate from Let's Encrypt via Certbot..."
docker compose run --rm --entrypoint "certbot certonly --webroot \
    -w /var/www/certbot \
    $STAGING_FLAG \
    --cert-name $PRIMARY_DOMAIN \
    --email $EMAIL \
    $DOMAIN_ARGS \
    --rsa-key-size 4096 \
    --agree-tos \
    --no-eff-email \
    --force-renewal" certbot

echo "4. Reloading Nginx with the generated SSL certificate..."
docker compose exec nginx nginx -s reload

echo "========================================================"
echo "✅ SSL Certificate successfully installed and active!"
echo "   Access your application at: https://${DOMAIN}"
echo "========================================================"
