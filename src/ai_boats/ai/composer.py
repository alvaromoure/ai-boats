import logging

from ai_boats.ai.prompts.composer import BROKER_COMPOSER_SYSTEM, PATRON_COMPOSER_SYSTEM
from ai_boats.config import settings

logger = logging.getLogger(__name__)


async def compose_reply(message: str, actor: str, context: dict | None = None) -> str:
    if not settings.anthropic_api_key:
        logger.warning("Anthropic not configured, returning fallback reply")
        return "Disculpa, el asistente de IA no está disponible ahora mismo."

    import anthropic

    ctx = context or {}
    if actor == "broker":
        system = BROKER_COMPOSER_SYSTEM.format(broker_name=ctx.get("broker_name", ""))
    else:
        system = PATRON_COMPOSER_SYSTEM.format(patron_name=ctx.get("patron_name", ""))

    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    response = await client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=500,
        system=system,
        messages=[{"role": "user", "content": message}],
    )
    return response.content[0].text.strip()
