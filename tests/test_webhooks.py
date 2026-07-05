"""Tests for WhatsApp and Telegram webhook endpoints."""
import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from ai_boats.config import settings


# ── WhatsApp verification ─────────────────────────────────────────────────────


async def test_whatsapp_verify_success(client: AsyncClient):
    resp = await client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": settings.whatsapp_verify_token,
            "hub.challenge": "test-challenge-123",
        },
    )
    assert resp.status_code == 200
    assert resp.text == "test-challenge-123"


async def test_whatsapp_verify_wrong_token(client: AsyncClient):
    resp = await client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "test-challenge-123",
        },
    )
    assert resp.status_code == 403


async def test_whatsapp_verify_wrong_mode(client: AsyncClient):
    resp = await client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "unsubscribe",
            "hub.verify_token": settings.whatsapp_verify_token,
            "hub.challenge": "test-challenge-123",
        },
    )
    assert resp.status_code == 403


# ── WhatsApp inbound ──────────────────────────────────────────────────────────


async def test_whatsapp_inbound_dispatches_message(client: AsyncClient):
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "messages": [{
                        "from": "+34600000001",
                        "text": {"body": "Hola, ¿tenéis barcos disponibles?"},
                        "id": "msg-001",
                        "timestamp": "1720000000",
                    }]
                }
            }]
        }]
    }
    with patch(
        "ai_boats.api.webhooks.route_inbound_message", new_callable=AsyncMock
    ) as mock_route:
        resp = await client.post("/webhooks/whatsapp", json=payload)

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    mock_route.assert_called_once_with(
        "+34600000001",
        "Hola, ¿tenéis barcos disponibles?",
        "msg-001",
        "1720000000",
    )


async def test_whatsapp_inbound_empty_messages_ok(client: AsyncClient):
    """Payloads without messages (e.g. status updates) must be accepted silently."""
    payload = {
        "entry": [{"changes": [{"value": {"statuses": [{"status": "read"}]}}]}]
    }
    resp = await client.post("/webhooks/whatsapp", json=payload)
    assert resp.status_code == 200


# ── Telegram inbound ──────────────────────────────────────────────────────────


def _tg_payload(chat_id: int, text: str, message_id: int = 1) -> dict:
    return {
        "update_id": 100,
        "message": {
            "message_id": message_id,
            "from": {"id": chat_id, "is_bot": False, "first_name": "Test"},
            "chat": {"id": chat_id, "type": "private"},
            "text": text,
            "date": 1720000000,
        },
    }


async def test_telegram_inbound_valid_secret(client: AsyncClient):
    with patch(
        "ai_boats.api.webhooks.route_telegram_message", new_callable=AsyncMock
    ) as mock_route:
        resp = await client.post(
            "/webhooks/telegram",
            json=_tg_payload(111111, "Hola bot"),
            headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
        )

    assert resp.status_code == 200
    mock_route.assert_called_once_with("111111", "Hola bot", 1)


async def test_telegram_inbound_invalid_secret(client: AsyncClient):
    resp = await client.post(
        "/webhooks/telegram",
        json=_tg_payload(111111, "Hola bot"),
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
    )
    assert resp.status_code == 401


async def test_telegram_inbound_no_text_skipped(client: AsyncClient):
    """Photo-only or sticker updates with no text must be accepted and not routed."""
    payload = {
        "update_id": 101,
        "message": {
            "message_id": 2,
            "chat": {"id": 111111, "type": "private"},
            "sticker": {},
            "date": 1720000000,
        },
    }
    with patch(
        "ai_boats.api.webhooks.route_telegram_message", new_callable=AsyncMock
    ) as mock_route:
        resp = await client.post(
            "/webhooks/telegram",
            json=payload,
            headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
        )

    assert resp.status_code == 200
    mock_route.assert_not_called()


async def test_telegram_non_message_update_ok(client: AsyncClient):
    """channel_post or other update types without message key must not crash."""
    payload = {"update_id": 102, "channel_post": {"text": "something"}}
    resp = await client.post(
        "/webhooks/telegram",
        json=payload,
        headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
    )
    assert resp.status_code == 200


# ── Health check ──────────────────────────────────────────────────────────────


async def test_health_check(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
