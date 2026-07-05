import json
import logging
from datetime import date, datetime

from ai_boats.ai.prompts.extractor import EXTRACTION_SYSTEM
from ai_boats.config import settings

logger = logging.getLogger(__name__)


async def extract_reservation_info(message: str) -> dict:
    if not settings.anthropic_api_key:
        logger.warning("Anthropic not configured, returning empty extraction")
        return {}

    import anthropic

    system = EXTRACTION_SYSTEM.format(year=datetime.now().year)
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    response = await client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=300,
        system=system,
        messages=[{"role": "user", "content": message}],
    )
    raw = response.content[0].text.strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Extractor returned non-JSON: %s", raw)
        return {}

    # Parse date strings into date objects
    for field in ("start_date", "end_date"):
        if field in data and isinstance(data[field], str):
            try:
                data[field] = date.fromisoformat(data[field])
            except ValueError:
                del data[field]

    return data
