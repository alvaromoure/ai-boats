import logging
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Broker
from ai_boats.ai.classifier import classify_intent
from ai_boats.ai.extractor import extract_reservation_info

logger = logging.getLogger(__name__)

ReplyCaller = Callable[[str], Awaitable[bool]]


async def handle_broker_message(
    db: AsyncSession, broker: Broker, body: str, reply: ReplyCaller
) -> None:
    intent = await classify_intent(body, actor="broker")
    logger.info("Broker %s intent: %s", broker.name, intent)

    if intent == "availability_check":
        info = await extract_reservation_info(body)
        if info.get("start_date") and info.get("end_date"):
            from ai_boats.services.availability import check_availability
            from ai_boats.schemas import AvailabilityQuery

            query = AvailabilityQuery(
                start_date=info["start_date"],
                end_date=info["end_date"],
                capacity=info.get("num_persons"),
            )
            results = await check_availability(db, query)
            available = [r for r in results if r.available]
            if available:
                lines = ["✅ Barcos disponibles:"]
                for r in available:
                    lines.append(f"• {r.boat_name} — {r.base_price}€/día")
                await reply("\n".join(lines))
            else:
                await reply("❌ No hay barcos disponibles para esas fechas.")
        else:
            await reply(
                "Para consultar disponibilidad necesito las fechas. "
                "¿Qué fechas necesitas? (ej: 15-20 julio)"
            )

    elif intent == "option_request":
        await reply(
            "Entendido. Voy a gestionar la opción. "
            "Por favor confirma: barco, fechas y nombre del cliente."
        )

    elif intent == "cancel":
        await reply("De acuerdo, cancelamos la opción. ¿Confirmas?")

    else:
        from ai_boats.ai.composer import compose_reply
        text = await compose_reply(body, actor="broker", context={"broker_name": broker.name})
        await reply(text)
