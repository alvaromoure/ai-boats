import logging
from datetime import date

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from ai_boats.database import async_session_factory
from ai_boats.services.option import expire_stale_options

logger = logging.getLogger(__name__)
_scheduler = AsyncIOScheduler()


async def start_scheduler() -> None:
    _scheduler.add_job(job_expire_options, "interval", minutes=15, id="expire_options")
    _scheduler.add_job(job_daily_briefing, "cron", hour=7, minute=0, id="daily_briefing")
    _scheduler.add_job(job_reminders, "cron", hour=9, minute=0, id="reminders")
    _scheduler.start()
    logger.info("Scheduler started")


async def stop_scheduler() -> None:
    _scheduler.shutdown(wait=False)
    logger.info("Scheduler stopped")


async def job_expire_options() -> None:
    async with async_session_factory() as db:
        expired = await expire_stale_options(db)
        if expired:
            logger.info("Expired %d stale options", expired)


async def job_daily_briefing() -> None:
    """Send today's sailing schedule to each patron."""
    from sqlalchemy import select
    from ai_boats.models import Patron, Reservation, ReservationStatus
    from ai_boats.telegram.client import send_message as tg_send
    from ai_boats.whatsapp.client import send_text_message as wa_send

    today = date.today()
    async with async_session_factory() as db:
        patrons = (
            await db.execute(select(Patron).where(Patron.active == True))  # noqa: E712
        ).scalars().all()

        for patron in patrons:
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
            if not reservations:
                continue

            lines = [f"🌅 Buenos días {patron.name}! Tus salidas de hoy ({today.strftime('%d/%m')}):"]
            for r in reservations:
                lines.append(f"• Reserva #{r.id} — Barco {r.boat_id}")
            msg = "\n".join(lines)

            if patron.telegram_chat_id:
                await tg_send(patron.telegram_chat_id, msg)
            elif patron.phone:
                await wa_send(patron.phone, msg)


async def job_reminders() -> None:
    """Send payment reminders to brokers for reservations starting in 1-2 days."""
    from datetime import timedelta
    from sqlalchemy import select, or_
    from ai_boats.models import Broker, Reservation, ReservationStatus
    from ai_boats.telegram.client import send_message as tg_send
    from ai_boats.whatsapp.client import send_text_message as wa_send

    today = date.today()
    reminder_dates = [today + timedelta(days=1), today + timedelta(days=2)]

    async with async_session_factory() as db:
        result = await db.execute(
            select(Reservation).where(
                Reservation.start_date.in_(reminder_dates),
                Reservation.status.in_([
                    ReservationStatus.confirmed,
                    ReservationStatus.deposit_paid,
                ]),
                Reservation.broker_id.isnot(None),
            )
        )
        reservations = result.scalars().all()

        for r in reservations:
            broker = await db.get(Broker, r.broker_id)
            if not broker:
                continue
            days_left = (r.start_date - today).days
            msg = (
                f"⏰ Recordatorio: La reserva #{r.id} sale en {days_left} día(s) ({r.start_date}).\n"
                f"Pendiente de cobro: {r.total_price - r.paid_amount:.2f}€"
            )
            if broker.telegram_chat_id:
                await tg_send(broker.telegram_chat_id, msg)
            elif broker.phone:
                await wa_send(broker.phone, msg)
