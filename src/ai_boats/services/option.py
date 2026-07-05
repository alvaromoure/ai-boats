from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.config import settings
from ai_boats.models import Option, OptionStatus
from ai_boats.schemas import OptionCreate
from ai_boats.services.availability import is_boat_available


async def create_option(db: AsyncSession, data: OptionCreate) -> Option:
    available = await is_boat_available(db, data.boat_id, data.start_date, data.end_date)
    if not available:
        raise HTTPException(status_code=409, detail="Boat not available for the selected dates")

    expires_at = datetime.now(tz=timezone.utc) + timedelta(hours=settings.option_expiry_hours)
    option = Option(
        **data.model_dump(),
        expires_at=expires_at,
        status=OptionStatus.active,
    )
    db.add(option)
    await db.commit()
    await db.refresh(option)
    return option


async def expire_stale_options(db: AsyncSession) -> int:
    now = datetime.now(tz=timezone.utc)
    result = await db.execute(
        select(Option).where(
            Option.status == OptionStatus.active,
            Option.expires_at < now,
        )
    )
    options = result.scalars().all()
    for opt in options:
        opt.status = OptionStatus.expired
    await db.commit()
    return len(options)


async def release_option(db: AsyncSession, option_id: int) -> Option:
    option = await db.get(Option, option_id)
    if not option:
        raise HTTPException(status_code=404, detail="Option not found")
    option.status = OptionStatus.released
    await db.commit()
    await db.refresh(option)
    return option
