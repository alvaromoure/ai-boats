import hashlib
import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from ai_boats.config import settings
from ai_boats.whatsapp.router import route_inbound_message
from ai_boats.telegram.router import route_telegram_message

logger = logging.getLogger(__name__)
router = APIRouter()


# ── WhatsApp ──────────────────────────────────────────────────────────────────

@router.get("/whatsapp")
async def whatsapp_verify(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/whatsapp")
async def whatsapp_inbound(request: Request, background_tasks: BackgroundTasks):
    body = await request.body()
    sig = request.headers.get("X-Hub-Signature-256", "")
    if settings.whatsapp_token:
        expected = "sha256=" + hmac.new(
            settings.whatsapp_token.encode(), body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    try:
        entry = payload["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]
        messages = value.get("messages", [])
        for msg in messages:
            phone = msg["from"]
            body_text = msg.get("text", {}).get("body", "")
            message_id = msg["id"]
            timestamp = msg["timestamp"]
            background_tasks.add_task(
                route_inbound_message, phone, body_text, message_id, timestamp
            )
    except (KeyError, IndexError) as e:
        logger.warning("Unexpected WhatsApp payload structure: %s", e)

    return {"status": "ok"}


# ── Telegram ──────────────────────────────────────────────────────────────────

@router.post("/telegram")
async def telegram_inbound(request: Request, background_tasks: BackgroundTasks):
    # Validate secret token header set during webhook registration
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if settings.telegram_webhook_secret and secret != settings.telegram_webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid Telegram secret")

    payload = await request.json()
    try:
        message = payload.get("message") or payload.get("edited_message")
        if not message:
            return {"status": "ok"}  # not a message update (e.g. channel post)

        chat_id = str(message["chat"]["id"])
        text = message.get("text", "")
        message_id = message["message_id"]

        if text:
            background_tasks.add_task(route_telegram_message, chat_id, text, message_id)
    except (KeyError, TypeError) as e:
        logger.warning("Unexpected Telegram payload structure: %s", e)

    return {"status": "ok"}


# ── PayPal ────────────────────────────────────────────────────────────────────

@router.post("/paypal")
async def paypal_webhook(request: Request, background_tasks: BackgroundTasks):
    payload = await request.json()
    event_type = payload.get("event_type", "")
    if event_type == "PAYMENT.CAPTURE.COMPLETED":
        from ai_boats.services.payment import handle_paypal_capture
        background_tasks.add_task(handle_paypal_capture, payload)
    return {"status": "ok"}
