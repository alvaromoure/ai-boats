import logging
from collections.abc import Awaitable, Callable
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Patron, Reservation, ReservationStatus

logger = logging.getLogger(__name__)

ReplyCaller = Callable[[str], Awaitable[bool]]


async def handle_patron_message(
    db: AsyncSession, patron: Patron, body: str, reply: ReplyCaller
) -> None:
    from ai_boats.ai.classifier import classify_intent

    intent = await classify_intent(body, actor="patron")
    logger.info("Patron %s intent: %s", patron.name, intent)

    if intent == "daily_briefing_request":
        today = date.today()
        result = await db.execute(
            select(Reservation).where(
                Reservation.patron_id == patron.id,
                Reservation.start_date == today,
                Reservation.status.in_([
                    ReservationStatus.confirmed,
                    ReservationStatus.deposit_paid,
                    ReservationStatus.fully_paid,
                ]),
            )
        )
        reservations = result.scalars().all()
        if reservations:
            lines = [f"📅 Salidas de hoy ({today.strftime('%d/%m')}):"]
            for r in reservations:
                lines.append(f"• Reserva #{r.id} — Barco {r.boat_id}")
            await reply("\n".join(lines))
        else:
            await reply("No tienes salidas programadas para hoy.")
    else:
        from ai_boats.ai.composer import compose_reply
        text = await compose_reply(body, actor="patron", context={"patron_name": patron.name})
        await reply(text)
