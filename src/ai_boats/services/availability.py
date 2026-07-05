from datetime import date

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Boat, BoatStatus, Option, OptionStatus, Reservation, ReservationStatus
from ai_boats.schemas import AvailabilityQuery, AvailabilityResult


async def check_availability(db: AsyncSession, query: AvailabilityQuery) -> list[AvailabilityResult]:
    boats_q = select(Boat).where(Boat.status == BoatStatus.available)
    if query.capacity:
        boats_q = boats_q.where(Boat.capacity >= query.capacity)
    boats = (await db.execute(boats_q)).scalars().all()

    blocked_boat_ids = await _get_blocked_boat_ids(db, query.start_date, query.end_date)

    return [
        AvailabilityResult(
            boat_id=boat.id,
            boat_name=boat.name,
            available=boat.id not in blocked_boat_ids,
            base_price=boat.base_price,
        )
        for boat in boats
    ]


async def is_boat_available(db: AsyncSession, boat_id: int, start: date, end: date) -> bool:
    blocked = await _get_blocked_boat_ids(db, start, end)
    return boat_id not in blocked


async def _get_blocked_boat_ids(db: AsyncSession, start: date, end: date) -> set[int]:
    overlap = and_(
        Reservation.start_date <= end,
        Reservation.end_date >= start,
    )
    res_q = select(Reservation.boat_id).where(
        overlap,
        Reservation.status.in_([
            ReservationStatus.option_held,
            ReservationStatus.confirmed,
            ReservationStatus.deposit_paid,
            ReservationStatus.fully_paid,
        ]),
    )
    opt_q = select(Option.boat_id).where(
        and_(Option.start_date <= end, Option.end_date >= start),
        Option.status == OptionStatus.active,
    )
    res_ids = (await db.execute(res_q)).scalars().all()
    opt_ids = (await db.execute(opt_q)).scalars().all()
    return set(res_ids) | set(opt_ids)
