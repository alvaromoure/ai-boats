from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Reservation, ReservationStatus
from ai_boats.schemas import ReservationCreate, ReservationOut, ReservationUpdate
from ai_boats.services.availability import is_boat_available


async def create_reservation(db: AsyncSession, data: ReservationCreate) -> Reservation:
    available = await is_boat_available(db, data.boat_id, data.start_date, data.end_date)
    if not available:
        raise HTTPException(status_code=409, detail="Boat not available for the selected dates")

    reservation = Reservation(**data.model_dump())
    db.add(reservation)
    await db.commit()
    await db.refresh(reservation)
    return reservation


async def update_reservation_status(
    db: AsyncSession, reservation_id: int, data: ReservationUpdate
) -> Reservation:
    reservation = await db.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(reservation, field, value)

    await db.commit()
    await db.refresh(reservation)
    return reservation
