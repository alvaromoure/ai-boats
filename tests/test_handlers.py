"""
Tests for the channel-agnostic message handlers.

All external calls (Claude AI, WhatsApp/Telegram send) are mocked so these
tests exercise only the handler logic: intent routing, DB queries, and the
messages that get sent back via the reply callable.
"""
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Boat, Broker, Patron, Reservation, ReservationStatus
from ai_boats.whatsapp.handlers.broker import handle_broker_message
from ai_boats.whatsapp.handlers.patron import handle_patron_message
from ai_boats.whatsapp.handlers.unknown import handle_unknown_message

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
IN_3_DAYS = TODAY + timedelta(days=3)


# ── Helpers ───────────────────────────────────────────────────────────────────


def make_reply() -> tuple[AsyncMock, list[str]]:
    """Return (reply_mock, captured_messages)."""
    messages: list[str] = []

    async def _reply(text: str) -> bool:
        messages.append(text)
        return True

    return AsyncMock(side_effect=_reply), messages


# ── Broker handler ────────────────────────────────────────────────────────────


async def test_broker_availability_check_with_dates(
    db: AsyncSession, boat: Boat, broker: Broker
):
    reply_mock, messages = make_reply()

    with (
        patch(
            "ai_boats.whatsapp.handlers.broker.classify_intent",
            new_callable=AsyncMock,
            return_value="availability_check",
        ),
        patch(
            "ai_boats.whatsapp.handlers.broker.extract_reservation_info",
            new_callable=AsyncMock,
            return_value={"start_date": TOMORROW, "end_date": IN_3_DAYS},
        ),
    ):
        await handle_broker_message(db, broker, "¿Hay barcos el 10?", reply_mock)

    assert len(messages) == 1
    # Should list available boats
    assert "Sea Breeze" in messages[0]
    assert "✅" in messages[0]


async def test_broker_availability_check_no_dates(
    db: AsyncSession, broker: Broker
):
    reply_mock, messages = make_reply()

    with (
        patch(
            "ai_boats.whatsapp.handlers.broker.classify_intent",
            new_callable=AsyncMock,
            return_value="availability_check",
        ),
        patch(
            "ai_boats.whatsapp.handlers.broker.extract_reservation_info",
            new_callable=AsyncMock,
            return_value={},  # no dates extracted
        ),
    ):
        await handle_broker_message(db, broker, "¿Qué tenéis?", reply_mock)

    assert len(messages) == 1
    assert "fechas" in messages[0].lower()


async def test_broker_availability_no_boats_available(
    db: AsyncSession, boat: Boat, broker: Broker
):
    """When all boats are blocked the reply must say no availability."""
    res = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        status=ReservationStatus.confirmed,
        total_price=Decimal("500.00"),
    )
    db.add(res)
    await db.commit()

    reply_mock, messages = make_reply()

    with (
        patch(
            "ai_boats.whatsapp.handlers.broker.classify_intent",
            new_callable=AsyncMock,
            return_value="availability_check",
        ),
        patch(
            "ai_boats.whatsapp.handlers.broker.extract_reservation_info",
            new_callable=AsyncMock,
            return_value={"start_date": TOMORROW, "end_date": IN_3_DAYS},
        ),
    ):
        await handle_broker_message(db, broker, "¿Hay barcos?", reply_mock)

    assert "❌" in messages[0]


async def test_broker_option_request_reply(db: AsyncSession, broker: Broker):
    reply_mock, messages = make_reply()

    with patch(
        "ai_boats.whatsapp.handlers.broker.classify_intent",
        new_callable=AsyncMock,
        return_value="option_request",
    ):
        await handle_broker_message(db, broker, "Quiero opción para el 15", reply_mock)

    assert len(messages) == 1
    assert "opción" in messages[0].lower()


async def test_broker_cancel_reply(db: AsyncSession, broker: Broker):
    reply_mock, messages = make_reply()

    with patch(
        "ai_boats.whatsapp.handlers.broker.classify_intent",
        new_callable=AsyncMock,
        return_value="cancel",
    ):
        await handle_broker_message(db, broker, "Cancelad la opción", reply_mock)

    assert "cancel" in messages[0].lower()


async def test_broker_general_uses_composer(db: AsyncSession, broker: Broker):
    reply_mock, messages = make_reply()

    with (
        patch(
            "ai_boats.whatsapp.handlers.broker.classify_intent",
            new_callable=AsyncMock,
            return_value="general",
        ),
        patch(
            "ai_boats.ai.composer.compose_reply",
            new_callable=AsyncMock,
            return_value="Hola, ¿en qué puedo ayudarte?",
        ),
    ):
        await handle_broker_message(db, broker, "Buenos días", reply_mock)

    assert messages[0] == "Hola, ¿en qué puedo ayudarte?"


# ── Patron handler ────────────────────────────────────────────────────────────


async def test_patron_daily_briefing_with_reservations(
    db: AsyncSession, boat: Boat, patron: Patron
):
    today = date.today()
    res = Reservation(
        boat_id=boat.id,
        patron_id=patron.id,
        start_date=today,
        end_date=today,
        status=ReservationStatus.confirmed,
        total_price=Decimal("500.00"),
    )
    db.add(res)
    await db.commit()

    reply_mock, messages = make_reply()

    # classify_intent is a lazy import inside the function body, so patch at the source
    with patch(
        "ai_boats.ai.classifier.classify_intent",
        new_callable=AsyncMock,
        return_value="daily_briefing_request",
    ):
        await handle_patron_message(db, patron, "¿Qué tengo hoy?", reply_mock)

    assert len(messages) == 1
    assert "📅" in messages[0]
    assert str(res.id) in messages[0]


async def test_patron_daily_briefing_no_sailings(db: AsyncSession, patron: Patron):
    reply_mock, messages = make_reply()

    with patch(
        "ai_boats.ai.classifier.classify_intent",
        new_callable=AsyncMock,
        return_value="daily_briefing_request",
    ):
        await handle_patron_message(db, patron, "¿Qué tengo hoy?", reply_mock)

    assert "no tienes" in messages[0].lower()


# ── Unknown handler ───────────────────────────────────────────────────────────


async def test_unknown_handler_sends_help_message(db: AsyncSession):
    reply_mock, messages = make_reply()
    await handle_unknown_message(db, "Hola", reply_mock)

    assert len(messages) == 1
    assert "AI Boats" in messages[0]
