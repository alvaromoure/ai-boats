import logging
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

ReplyCaller = Callable[[str], Awaitable[bool]]


async def handle_unknown_message(db: AsyncSession, body: str, reply: ReplyCaller) -> None:
    logger.info("Message from unknown sender")
    await reply(
        "Hola 👋 Este es el sistema de gestión de AI Boats. "
        "Si eres broker o patrón, contacta con el responsable para activar tu cuenta."
    )
