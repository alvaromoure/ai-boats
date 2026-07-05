# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Problema de Negocio

Sistema de gestión para una empresa de alquiler de barcos (10-25 barcos) en Ibiza. Actores: **responsable** (gestor de la empresa), **brokers** (consiguen clientes y firman contratos), **patrones** (capitanes de los barcos).

### Flujo de reserva
1. Cliente pide barco (vía broker o directamente)
2. Empresa da una **opción** temporal al broker (reserva tentativa)
3. Broker confirma o rechaza el contrato
4. Empresa genera link de pago (50% depósito)
5. Resto cobrado por broker/patrón (TPV, efectivo, Bizum, o 2º link)

### Problemas a resolver (P1-P6)
- **P1**: Brokers no dan toda la info (DNI, nombre, nº personas). IA mantiene estado y hace follow-up automático por WhatsApp.
- **P2**: Grupo de WhatsApp donde se piden barcos. IA monitorea, consulta disponibilidad, y responde por privado con ofertas.
- **P3**: Pagos caóticos (TPV, links, efectivo, Bizum). Consolidar todo: PayPal webhook + parsing de mensajes WhatsApp.
- **P4**: Opciones sin respuesta. Si broker B pide el mismo barco, IA pregunta a broker A. Si no responde → libera automáticamente.
- **P5**: Recordatorios 1-2 días antes: broker (cobra), patrón (navega), cliente (confirmación).
- **P6**: Briefing diario a patrones (salidas del día). IA responde preguntas de hora/lugar consultando la DB.

Además: reemplazar la app actual de inventario de barcos (cerrada, sin API) con gestión de flota, fotos, y estadísticas.

---

## Arquitectura

```
Hetzner VPS (CX22 — 5€/mes)
┌──────────────────────────────────────────────────────┐
│  Docker Compose                                       │
│  ┌────────────┐  ┌────────────┐  ┌───────────────┐  │
│  │   Caddy    │  │  FastAPI   │  │  PostgreSQL   │  │
│  │  (HTTPS)   │→ │  + HTMX    │↔ │               │  │
│  └────────────┘  │  + Sched.  │  └───────────────┘  │
│                  └─────┬──────┘                      │
│                        │                             │
│              ┌─────────┼──────────┐                  │
│              ▼         ▼          ▼                  │
│      WhatsApp     Claude API    PayPal               │
│      Cloud API    (Haiku/Sonnet)                     │
└──────────────────────────────────────────────────────┘
```

Monolito modular: FastAPI (HTTP + webhooks) + APScheduler (tareas programadas). Sin microservicios.

---

## Stack

| Capa | Tecnología |
|------|------------|
| Runtime | Python 3.14, uv |
| Web | FastAPI + Uvicorn |
| DB | PostgreSQL 16, SQLAlchemy 2.0 async, Alembic |
| Admin panel | Jinja2 + HTMX (server-rendered) |
| AI | Claude API — Haiku (clasificación/extracción), Sonnet (composición) |
| WhatsApp | Meta WhatsApp Business Cloud API |
| Pagos | PayPal REST SDK + parsing IA para Bizum/efectivo |
| Scheduler | APScheduler (in-process) |
| Deploy | Docker Compose + Caddy (auto-SSL) |

---

## Modelo de Datos

- **Boat**: id, name, type, capacity, base_price, status, photos
- **Broker**: id, name, phone, commission_rate
- **Patron**: id, name, phone, license_info
- **Client**: id, name, dni, phone, email, num_persons
- **Reservation**: id, boat_id, client_id, broker_id, patron_id, start/end_date, status, total_price, paid_amount, option_expires_at
- **Payment**: id, reservation_id, amount, method (paypal/bizum/tpv/cash), status, reference, confirmed_at
- **Option**: id, reservation_id, broker_id, boat_id, dates, expires_at, status (active/confirmed/expired/released)
- **ConversationLog**: id, phone, direction, message, intent, ai_response, reservation_id, timestamp

Estados de reserva: `option_held` → `confirmed` → `deposit_paid` → `fully_paid` → `completed` | `cancelled`

---

## Estructura del Proyecto

```
ai-boats/
├── pyproject.toml
├── docker-compose.yml / Dockerfile / Caddyfile
├── alembic.ini + migrations/
├── src/ai_boats/
│   ├── main.py              # FastAPI app + lifespan
│   ├── config.py            # Pydantic settings (.env)
│   ├── database.py          # SQLAlchemy async engine
│   ├── models/              # SQLAlchemy models
│   ├── schemas/             # Pydantic DTOs
│   ├── api/                 # Routers: webhooks, admin, public, payments
│   ├── services/            # Lógica: availability, reservation, option, payment
│   ├── whatsapp/            # Client API + message router + handlers por actor
│   ├── ai/                  # classifier, extractor, composer + prompts/
│   ├── scheduler/           # option_expiry, reminders, daily_briefing
│   └── templates/           # Jinja2 HTML (admin panel)
└── tests/
```

---

## Comandos de Desarrollo

```bash
# Instalar dependencias
uv sync

# Dev server
uv run uvicorn ai_boats.main:app --reload

# Tests
uv run pytest tests/
uv run pytest tests/test_services.py::test_availability -v  # test individual

# Migraciones
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "description"

# Docker (producción local)
docker compose up --build

# Linting
uv run ruff check src/
uv run ruff format src/
```

---

## Reglas de IA

- La IA NUNCA inventa datos de disponibilidad/precios — siempre consulta la DB
- Haiku para tareas simples (clasificación, extracción), Sonnet solo cuando se necesita composición natural
- Toda interacción IA se loguea en ConversationLog para auditoría
- Los mensajes proactivos usan templates pre-aprobados de WhatsApp

---

## Integración WhatsApp

- Webhooks entrantes: `POST /webhooks/whatsapp` → router clasifica por sender → handler específico
- Mensajes salientes: templates pre-aprobados (recordatorios, petición info, links pago, briefing)
- El sistema necesita: cuenta Meta Business verificada + número dedicado
- Coste: ~0.04-0.06€/conversación saliente, entrantes gratis (primeras 1000/mes)
