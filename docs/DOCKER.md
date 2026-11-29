# Docker Setup & Deployment Guide

This guide covers running Coach Pearl using Docker and Docker Compose with optimized multi-stage containers, PostgreSQL, Redis, Daphne ASGI, Nginx, and automated SSL certificate management with Certbot (Let's Encrypt).

---

## 1. Architecture Overview

The containerized stack consists of 5 isolated services connected via a dedicated bridge network:

```
                      +-----------------------------+
                      |         Host Machine        |
                      |   (Port 80 / Port 443)      |
                      +--------------+--------------+
                                     |
                                     v
                      +-----------------------------+       +-------------------------+
                      |       Nginx (Reverse Proxy) |<----->|     Certbot Service     |
                      |    - HTTP (80) & HTTPS (443)|       |  - Auto SSL Generation  |
                      |    - Static & Media files   |       |  - 12h Renewal Loop     |
                      |    - WebSocket Proxy (/ws/) |       |  - Let's Encrypt ACME   |
                      |    - Auto Temp Cert Fallback|       +-------------------------+
                      +--------------+--------------+
                                     |
                                     v
                      +-----------------------------+
                      |      Web (Daphne ASGI)      |
                      |    - Django 6.0 REST API    |
                      |    - Channels WebSockets    |
                      |    - Non-root user (appuser)|
                      +-------+-------------+-------+
                              |             |
                              v             v
       +-------------------------+       +-------------------------+
       |   PostgreSQL 16 Alpine  |       |     Redis 7 Alpine      |
       |     (coach_pearl_db)    |       |   (coach_pearl_redis)   |
       |  - Persistent storage   |       |  - Channels layer       |
       |  - Healthcheck enabled  |       |  - Cache backend        |
       +-------------------------+       +-------------------------+
```

---

## 2. Prerequisites

- [Docker](https://docs.docker.com/get-docker/) (v24.0+)
- [Docker Compose](https://docs.docker.com/compose/) (v2.20+)

---

## 3. Environment Setup

Copy `.env.example` to `.env` and fill in your configuration:

```bash
cp .env.example .env
```

Key environment variables for Docker and SSL:

| Variable | Description | Default |
| :--- | :--- | :--- |
| `DOMAIN_NAME` | Domain name for Nginx & SSL certs | `example.com` |
| `CERTBOT_EMAIL` | Email address for Let's Encrypt renewal notices | `admin@example.com` |
| `CERTBOT_STAGING`| Set to `1` or `true` to use Let's Encrypt staging | `0` |
| `DATABASE_TYPE` | Database driver (`postgres` or `sqlite`) | `postgres` |
| `POSTGRES_DB` | PostgreSQL database name | `coach_pearl` |
| `POSTGRES_USER` | PostgreSQL user | `postgres` |
| `POSTGRES_PASSWORD`| PostgreSQL password | `postgres` |
| `POSTGRES_HOST` | PostgreSQL host (internal service name) | `db` |
| `POSTGRES_PORT` | PostgreSQL port | `5432` |
| `REDIS_HOST` | Redis host (internal service name) | `redis` |
| `REDIS_PORT` | Redis port | `6379` |
| `RUN_MIGRATIONS` | Automatically run `migrate` on startup | `true` |
| `RUN_COLLECTSTATIC`| Automatically run `collectstatic` on startup | `true` |

---

## 4. SSL & HTTPS Setup (Certbot)

### Automatic Mode
1. Set `DOMAIN_NAME` and `CERTBOT_EMAIL` in `.env`:
   ```env
   DOMAIN_NAME=api.coachpearl.com
   CERTBOT_EMAIL=admin@coachpearl.com
   CERTBOT_STAGING=0
   ```
2. Start the stack:
   ```bash
   docker compose up --build -d
   ```
   - Nginx boots up with a fallback self-signed certificate if real certificates do not exist yet.
   - The `certbot` container detects the uncertified domain, issues a challenge via HTTP-01 on port 80, requests a production certificate from Let's Encrypt, and enters a 12-hour automated renewal loop.

### Manual / Script Mode (`setup-ssl.sh`)
You can also run the dedicated SSL setup script anytime:

```bash
chmod +x setup-ssl.sh
./setup-ssl.sh
```

Or pass domain and email explicitly:
```bash
./setup-ssl.sh api.coachpearl.com admin@coachpearl.com
```

---

## 5. Running the Stack

### Production Mode

Build and start all services in detached mode:

```bash
docker compose up --build -d
```

Check status of containers:

```bash
docker compose ps
```

View real-time logs:

```bash
docker compose logs -f
```

View logs for specific services:

```bash
docker compose logs -f nginx
docker compose logs -f certbot
docker compose logs -f web
docker compose logs -f db
docker compose logs -f redis
```

Stop all services:

```bash
docker compose down
```

Stop and remove volumes (⚠️ destroys database and certificates data):

```bash
docker compose down -v
```

---

### Local Development Mode (with Live Reloading)

For local development with live code reloading and exposed ports:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

- Web API: `http://localhost:8000` (Direct) or `http://localhost:8080` (via Nginx)
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

---

## 6. Common Management Commands

### Execute Django Management Commands

Run any `manage.py` command inside the running `web` container:

```bash
# Create superuser
docker compose exec web python manage.py createsuperuser

# Make migrations
docker compose exec web python manage.py makemigrations

# Apply migrations
docker compose exec web python manage.py migrate

# Django Shell
docker compose exec web python manage.py shell

# Run tests
docker compose exec web python manage.py test --no-input
```

### Force SSL Certificate Renewal

```bash
docker compose run --rm certbot renew --force-renewal
docker compose exec nginx nginx -s reload
```

### Database Backup & Restore

**Backup:**
```bash
docker compose exec db pg_dump -U postgres coach_pearl > backup.sql
```

**Restore:**
```bash
cat backup.sql | docker compose exec -T db psql -U postgres -d coach_pearl
```

---

## 7. Image Optimizations & Security Highlights

1. **Multi-Stage Build**:
   - `builder` stage compiles all dependencies and wheels.
   - `runner` stage contains only lightweight runtime libraries (`libpq5`, `curl`), discarding compilers and temporary build files.
2. **Non-root Execution**:
   - The application runs under an unprivileged user `appuser` (UID: 1000) for enhanced security.
3. **Automated SSL & HTTP-to-HTTPS Redirection**:
   - Nginx forces modern TLSv1.2 & TLSv1.3 protocols, HSTS headers, secure ciphers, and forwards WebSocket upgrades.
4. **Self-Healing Nginx Bootstrapping**:
   - Nginx creates a temporary self-signed certificate on initial boot so it never crashes if Let's Encrypt certificates are not yet present, guaranteeing ACME HTTP-01 challenges can be verified smoothly.
