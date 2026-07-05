import logging

import httpx

from ai_boats.config import settings

logger = logging.getLogger(__name__)

WHATSAPP_API_BASE = "https://graph.facebook.com/v21.0"


async def send_text_message(to: str, body: str) -> bool:
    if not settings.whatsapp_token or not settings.whatsapp_phone_id:
        logger.warning("WhatsApp not configured, skipping message to %s", to)
        return False

    url = f"{WHATSAPP_API_BASE}/{settings.whatsapp_phone_id}/messages"
    headers = {"Authorization": f"Bearer {settings.whatsapp_token}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json=payload, headers=headers, timeout=10)
        if resp.status_code != 200:
            logger.error("WhatsApp send failed (%s): %s", resp.status_code, resp.text)
            return False
        return True


async def send_template_message(to: str, template_name: str, components: list) -> bool:
    if not settings.whatsapp_token or not settings.whatsapp_phone_id:
        logger.warning("WhatsApp not configured, skipping template to %s", to)
        return False

    url = f"{WHATSAPP_API_BASE}/{settings.whatsapp_phone_id}/messages"
    headers = {"Authorization": f"Bearer {settings.whatsapp_token}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": "es"},
            "components": components,
        },
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json=payload, headers=headers, timeout=10)
        if resp.status_code != 200:
            logger.error("WhatsApp template send failed (%s): %s", resp.status_code, resp.text)
            return False
        return True
