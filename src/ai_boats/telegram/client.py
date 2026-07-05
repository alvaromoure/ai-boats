import logging

import httpx

from ai_boats.config import settings

logger = logging.getLogger(__name__)

TG_API = "https://api.telegram.org/bot{token}/{method}"


def _url(method: str) -> str:
    return TG_API.format(token=settings.telegram_bot_token, method=method)


async def send_message(chat_id: str | int, text: str) -> bool:
    if not settings.telegram_bot_token:
        logger.warning("Telegram not configured, skipping message to %s", chat_id)
        return False
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            _url("sendMessage"),
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            timeout=10,
        )
        if resp.status_code != 200:
            logger.error("Telegram sendMessage failed (%s): %s", resp.status_code, resp.text)
            return False
        return True


async def set_webhook(webhook_url: str) -> dict:
    """Register the bot webhook with Telegram. Call once after deploy."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            _url("setWebhook"),
            json={
                "url": webhook_url,
                "secret_token": settings.telegram_webhook_secret,
                "allowed_updates": ["message"],
            },
            timeout=10,
        )
        return resp.json()


async def delete_webhook() -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.post(_url("deleteWebhook"), timeout=10)
        return resp.json()


async def get_webhook_info() -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(_url("getWebhookInfo"), timeout=10)
        return resp.json()
