"""Tests for option creation, expiry, and release."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Boat, Broker, Option, OptionStatus, Reservation, ReservationStatus
from ai_boats.schemas import OptionCreate
from ai_boats.services.option import create_option, expire_stale_options, release_option

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
IN_3_DAYS = TODAY + timedelta(days=3)


# ── create_option ─────────────────────────────────────────────────────────────


async def test_create_option_success(db: AsyncSession, boat: Boat, broker: Broker):
    data = OptionCreate(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
    )
    opt = await create_option(db, data)

    assert opt.id is not None
    assert opt.status == OptionStatus.active
    # SQLite strips timezone info; compare as naive UTC
    assert opt.expires_at > datetime.now()


async def test_create_option_blocks_same_dates(db: AsyncSession, boat: Boat, broker: Broker):
    """A second option for the same boat and dates must be rejected."""
    from fastapi import HTTPException

    data = OptionCreate(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
    )
    await create_option(db, data)  # first succeeds

    with pytest.raises(HTTPException) as exc_info:
        await create_option(db, data)  # second conflicts

    assert exc_info.value.status_code == 409


async def test_create_option_conflict_with_reservation(
    db: AsyncSession, boat: Boat, broker: Broker
):
    from fastapi import HTTPException

    res = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        status=ReservationStatus.confirmed,
        total_price=Decimal("1500.00"),
    )
    db.add(res)
    await db.commit()

    data = OptionCreate(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
    )
    with pytest.raises(HTTPException) as exc_info:
        await create_option(db, data)

    assert exc_info.value.status_code == 409


# ── expire_stale_options ──────────────────────────────────────────────────────


async def test_expire_stale_options(db: AsyncSession, boat: Boat, broker: Broker):
    now = datetime.now(tz=timezone.utc)
    stale = Option(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        expires_at=now - timedelta(hours=1),  # already past
        status=OptionStatus.active,
    )
    db.add(stale)
    await db.commit()

    count = await expire_stale_options(db)

    assert count == 1
    await db.refresh(stale)
    assert stale.status == OptionStatus.expired


async def test_expire_does_not_touch_future_options(db: AsyncSession, boat: Boat, broker: Broker):
    now = datetime.now(tz=timezone.utc)
    fresh = Option(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        expires_at=now + timedelta(hours=23),  # still valid
        status=OptionStatus.active,
    )
    db.add(fresh)
    await db.commit()

    count = await expire_stale_options(db)

    assert count == 0
    await db.refresh(fresh)
    assert fresh.status == OptionStatus.active


async def test_expire_only_active_options(db: AsyncSession, boat: Boat, broker: Broker):
    """Already-expired options must not be double-counted."""
    now = datetime.now(tz=timezone.utc)
    already_expired = Option(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        expires_at=now - timedelta(hours=2),
        status=OptionStatus.expired,  # already marked
    )
    db.add(already_expired)
    await db.commit()

    count = await expire_stale_options(db)
    assert count == 0


# ── release_option ────────────────────────────────────────────────────────────


async def test_release_option(db: AsyncSession, boat: Boat, broker: Broker):
    now = datetime.now(tz=timezone.utc)
    opt = Option(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        expires_at=now + timedelta(hours=24),
        status=OptionStatus.active,
    )
    db.add(opt)
    await db.commit()
    await db.refresh(opt)

    released = await release_option(db, opt.id)
    assert released.status == OptionStatus.released


async def test_release_nonexistent_option_raises_404(db: AsyncSession):
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        await release_option(db, 9999)

    assert exc_info.value.status_code == 404
