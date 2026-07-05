import logging
from datetime import datetime, timezone
from functools import partial

from sqlalchemy import select

from ai_boats.database import async_session_factory
from ai_boats.models import Broker, ConversationLog, MessageDirection, Patron
from ai_boats.whatsapp.client import send_text_message
from ai_boats.whatsapp.handlers.broker import handle_broker_message
from ai_boats.whatsapp.handlers.patron import handle_patron_message
from ai_boats.whatsapp.handlers.unknown import handle_unknown_message

logger = logging.getLogger(__name__)


async def route_inbound_message(
    phone: str, body: str, message_id: str, timestamp: str
) -> None:
    async with async_session_factory() as db:
        # Log inbound message
        log = ConversationLog(
            phone=phone,
            direction=MessageDirection.inbound,
            message=body,
            timestamp=datetime.now(tz=timezone.utc),
        )
        db.add(log)
        await db.commit()

        reply = partial(send_text_message, phone)

        # Identify sender role
        broker = (
            await db.execute(select(Broker).where(Broker.phone == phone, Broker.active == True))  # noqa: E712
        ).scalar_one_or_none()

        patron = (
            await db.execute(select(Patron).where(Patron.phone == phone, Patron.active == True))  # noqa: E712
        ).scalar_one_or_none()

        if broker:
            await handle_broker_message(db, broker, body, reply)
        elif patron:
            await handle_patron_message(db, patron, body, reply)
        else:
            await handle_unknown_message(db, body, reply)
