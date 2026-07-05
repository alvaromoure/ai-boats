# AI Boats

AI-powered management system for a boat rental company in Ibiza. Handles availability queries, broker options, payment tracking, and automated reminders — all via WhatsApp and/or Telegram.

---

## Table of Contents

1. [Architecture overview](#architecture-overview)
2. [Requirements](#requirements)
3. [Environment setup](#environment-setup)
4. [Running locally (Telegram-first)](#running-locally-telegram-first)
5. [Running in production (Hetzner VPS)](#running-in-production-hetzner-vps)
6. [Adding brokers and patrons](#adding-brokers-and-patrons)
7. [API reference](#api-reference)
8. [Development commands](#development-commands)

---

## Architecture overview

```
Incoming message (Telegram or WhatsApp)
        │
        ▼
POST /webhooks/telegram  or  POST /webhooks/whatsapp
        │
        ▼
  router.py  ──  looks up sender in DB (by telegram_chat_id or phone)
        │
        ├── known broker  →  handle_broker_message()
        ├── known patron  →  handle_patron_message()
        └── unknown       →  handle_unknown_message()
                │
                ▼
        classify_intent()   [Claude Haiku — fast, cheap]
                │
                ├── availability_check  →  queries DB, returns available boats
                ├── option_request      →  asks broker to confirm details
                ├── daily_briefing      →  returns today's sailings for patron
                └── general             →  compose_reply() [Claude Sonnet]
                │
                ▼
        send_message()  →  Telegram Bot API  or  WhatsApp Cloud API
```

The handlers are **channel-agnostic** — the same broker/patron logic runs whether the message comes from Telegram or WhatsApp. The channel only affects how the reply is sent.

---

## Requirements

| Tool | Version | Notes |
|------|---------|-------|
| Python | 3.12+ | 3.14 also works |
| [uv](https://docs.astral.sh/uv/) | latest | fast package manager |
| Docker + Docker Compose | latest | for Postgres and production |
| ngrok (local dev only) | latest | exposes localhost over HTTPS |

---

## Environment setup

### 1. Clone and install dependencies

```bash
git clone https://github.com/your-org/ai-boats.git
cd ai-boats
uv sync
```

### 2. Create your `.env` file

```bash
cp .env.example .env
```

Open `.env` and fill in the values. Here is what each variable does:

```bash
# ── Database ──────────────────────────────────────────────────────────────────
DATABASE_URL=postgresql+asyncpg://aiboats:aiboats@localhost:5432/aiboats
# When using Docker Compose, change localhost → db (the service name)

SECRET_KEY=change-me-in-production
# Any long random string. Used for internal signing.

# ── Telegram ──────────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN=123456:ABCdef...
# Get this from @BotFather on Telegram (/newbot command).

TELEGRAM_WEBHOOK_SECRET=boats-tg-secret
# Any random string. Telegram sends it as a header so we can verify requests.

# ── WhatsApp (Meta Business API) ─────────────────────────────────────────────
# Leave blank while testing with Telegram. Fill in later.
WHATSAPP_TOKEN=
WHATSAPP_PHONE_ID=
WHATSAPP_VERIFY_TOKEN=boats-verify-token
WHATSAPP_BUSINESS_ACCOUNT_ID=

# ── Anthropic (Claude AI) ─────────────────────────────────────────────────────
ANTHROPIC_API_KEY=sk-ant-...
# From https://console.anthropic.com/
# If left blank, all intents fall back to "general" and the bot replies
# with a static fallback message. The app still runs — useful for testing.

# ── PayPal ────────────────────────────────────────────────────────────────────
PAYPAL_CLIENT_ID=
PAYPAL_CLIENT_SECRET=
PAYPAL_MODE=sandbox   # change to "live" in production

# ── App ───────────────────────────────────────────────────────────────────────
BASE_URL=https://your-ngrok-url.ngrok.io   # or your real domain in production
DEBUG=false
OPTION_EXPIRY_HOURS=24
```

---

## Running locally (Telegram-first)

### Step 1 — Create a Telegram bot

1. Open Telegram and message **@BotFather**
2. Send `/newbot`, follow the prompts, choose a name and username
3. Copy the **token** (looks like `123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ`)
4. Paste it as `TELEGRAM_BOT_TOKEN` in your `.env`

### Step 2 — Start Postgres

```bash
docker compose up db -d
```

This starts a Postgres 16 container on port 5432 with credentials `aiboats/aiboats`.

### Step 3 — Run database migrations

```bash
uv run alembic upgrade head
```

This creates all tables (boats, brokers, patrons, reservations, options, payments, conversation_logs).

### Step 4 — Start the server

```bash
uv run uvicorn ai_boats.main:app --reload
```

The API is now running at `http://localhost:8000`. Open `http://localhost:8000/docs` to see the interactive API docs.

### Step 5 — Expose localhost with ngrok

Telegram webhooks require a public HTTPS URL. In a separate terminal:

```bash
ngrok http 8000
```

Copy the `https://xxxx.ngrok.io` URL and update `BASE_URL` in your `.env`, then **restart the server** so it picks up the new value.

### Step 6 — Register the webhook with Telegram

Call this endpoint once. It tells Telegram where to send messages:

```bash
curl -X POST http://localhost:8000/admin/telegram/set-webhook
```

You should get back `{"ok": true, "result": true, ...}`.

Verify the webhook is registered:

```bash
curl http://localhost:8000/admin/telegram/webhook-info
```

---

## Running in production (Hetzner VPS)

### Step 1 — Point your domain DNS to the server

Add an A record: `yourdomain.com → <VPS IP>`. Wait for propagation.

### Step 2 — Deploy

```bash
# SSH into the VPS
ssh root@<VPS-IP>

git clone https://github.com/your-org/ai-boats.git
cd ai-boats
cp .env.example .env
# Edit .env — set BASE_URL=https://yourdomain.com and all API keys

# Edit Caddyfile — replace yourdomain.com with your real domain

docker compose up --build -d
```

Caddy automatically obtains and renews a free SSL certificate via Let's Encrypt.

### Step 3 — Register the Telegram webhook

```bash
curl -X POST https://yourdomain.com/admin/telegram/set-webhook
```

Done. The app is live.

---

## Adding brokers and patrons

Brokers and patrons must be registered in the database before the bot can recognize them by their Telegram account or phone number.

### Find your Telegram user ID

Message **@userinfobot** on Telegram. It replies with your numeric user ID (e.g. `123456789`). This is the value for `telegram_chat_id`.

### Register a broker

```bash
curl -X POST http://localhost:8000/admin/brokers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "María García",
    "phone": "+34600000001",
    "telegram_chat_id": "123456789",
    "commission_rate": 0.10
  }'
```

### Register a patron

```bash
curl -X POST http://localhost:8000/admin/patrons \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Carlos Ruiz",
    "phone": "+34600000002",
    "telegram_chat_id": "987654321",
    "license_info": "PNB-12345"
  }'
```

### Update an existing user's Telegram ID

```bash
curl -X PATCH http://localhost:8000/admin/brokers/1 \
  -H "Content-Type: application/json" \
  -d '{"telegram_chat_id": "123456789"}'
```

Once registered, messages from that Telegram account are automatically routed to the correct handler.

---

## API reference

The full interactive API docs are at `/docs` (Swagger UI) when the server is running.

| Prefix | Purpose |
|--------|---------|
| `GET/POST /admin/boats` | Fleet management (add, update boats) |
| `GET/POST /admin/brokers` | Broker management |
| `GET/POST /admin/patrons` | Patron management |
| `GET/POST /admin/clients` | Client records |
| `GET/POST /admin/reservations` | Reservations |
| `GET/POST /admin/options` | Temporary holds (options) |
| `POST /api/availability` | Check boat availability for a date range |
| `POST /payments/paypal/create` | Generate a PayPal payment link |
| `POST /payments/manual` | Record a cash/Bizum/TPV payment |
| `GET /webhooks/whatsapp` | WhatsApp webhook verification |
| `POST /webhooks/whatsapp` | Inbound WhatsApp messages |
| `POST /webhooks/telegram` | Inbound Telegram updates |
| `POST /admin/telegram/set-webhook` | Register Telegram webhook URL |
| `GET /admin/telegram/webhook-info` | Check current webhook status |
| `DELETE /admin/telegram/webhook` | Remove Telegram webhook |
| `GET /health` | Health check |

---

## Development commands

```bash
# Install dependencies
uv sync

# Dev server with auto-reload
uv run uvicorn ai_boats.main:app --reload

# Run all tests
uv run pytest

# Run a specific test
uv run pytest tests/test_services.py::test_availability -v

# Create a new migration after changing models
uv run alembic revision --autogenerate -m "add column xyz"

# Apply migrations
uv run alembic upgrade head

# Roll back one migration
uv run alembic downgrade -1

# Lint and format
uv run ruff check src/
uv run ruff format src/

# Start only Postgres (for local dev)
docker compose up db -d

# Full production stack
docker compose up --build -d

# View logs
docker compose logs -f app
```
