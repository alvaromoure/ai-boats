import logging

from ai_boats.ai.prompts.classifier import BROKER_SYSTEM, PATRON_SYSTEM
from ai_boats.config import settings

logger = logging.getLogger(__name__)

_VALID_BROKER_INTENTS = {
    "availability_check",
    "option_request",
    "option_confirm",
    "option_cancel",
    "payment_info",
    "info_update",
    "general",
}

_VALID_PATRON_INTENTS = {
    "daily_briefing_request",
    "schedule_query",
    "payment_confirm",
    "general",
}


async def classify_intent(message: str, actor: str) -> str:
    if not settings.anthropic_api_key:
        logger.warning("Anthropic not configured, returning 'general'")
        return "general"

    import anthropic

    system = BROKER_SYSTEM if actor == "broker" else PATRON_SYSTEM
    valid = _VALID_BROKER_INTENTS if actor == "broker" else _VALID_PATRON_INTENTS

    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    response = await client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=20,
        system=system,
        messages=[{"role": "user", "content": message}],
    )
    intent = response.content[0].text.strip().lower()
    if intent not in valid:
        logger.warning("Unexpected intent '%s', falling back to 'general'", intent)
        return "general"
    return intent
