"""Tests for the availability service — the core scheduling logic."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Boat, BoatStatus, Option, OptionStatus, Reservation, ReservationStatus
from ai_boats.schemas import AvailabilityQuery
from ai_boats.services.availability import check_availability, is_boat_available

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
IN_3_DAYS = TODAY + timedelta(days=3)
IN_5_DAYS = TODAY + timedelta(days=5)
IN_7_DAYS = TODAY + timedelta(days=7)


# ── check_availability ────────────────────────────────────────────────────────


async def test_available_when_no_reservations(db: AsyncSession, boat: Boat):
    query = AvailabilityQuery(start_date=TOMORROW, end_date=IN_3_DAYS)
    results = await check_availability(db, query)

    assert len(results) == 1
    assert results[0].boat_id == boat.id
    assert results[0].available is True


async def test_blocked_by_overlapping_reservation(db: AsyncSession, boat: Boat, broker: Broker):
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

    query = AvailabilityQuery(start_date=TOMORROW, end_date=IN_3_DAYS)
    results = await check_availability(db, query)

    assert results[0].available is False


async def test_not_blocked_by_adjacent_reservation(db: AsyncSession, boat: Boat, broker: Broker):
    """A reservation ending on day X does not block a query starting on day X+1."""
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

    # Query starts the day after the reservation ends
    query = AvailabilityQuery(start_date=IN_3_DAYS + timedelta(days=1), end_date=IN_5_DAYS)
    results = await check_availability(db, query)

    assert results[0].available is True


async def test_blocked_by_active_option(db: AsyncSession, boat: Boat, broker: Broker):
    from datetime import datetime, timezone, timedelta as td

    opt = Option(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        expires_at=datetime.now(tz=timezone.utc) + td(hours=24),
        status=OptionStatus.active,
    )
    db.add(opt)
    await db.commit()

    query = AvailabilityQuery(start_date=TOMORROW, end_date=IN_3_DAYS)
    results = await check_availability(db, query)

    assert results[0].available is False


async def test_expired_option_does_not_block(db: AsyncSession, boat: Boat, broker: Broker):
    from datetime import datetime, timezone, timedelta as td

    opt = Option(
        broker_id=broker.id,
        boat_id=boat.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        expires_at=datetime.now(tz=timezone.utc) - td(hours=1),
        status=OptionStatus.expired,
    )
    db.add(opt)
    await db.commit()

    query = AvailabilityQuery(start_date=TOMORROW, end_date=IN_3_DAYS)
    results = await check_availability(db, query)

    assert results[0].available is True


async def test_cancelled_reservation_does_not_block(db: AsyncSession, boat: Boat, broker: Broker):
    res = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        status=ReservationStatus.cancelled,
        total_price=Decimal("500.00"),
    )
    db.add(res)
    await db.commit()

    query = AvailabilityQuery(start_date=TOMORROW, end_date=IN_3_DAYS)
    results = await check_availability(db, query)

    assert results[0].available is True


async def test_capacity_filter_excludes_small_boats(
    db: AsyncSession, boat: Boat, small_boat: Boat
):
    """Only boats with capacity >= requested should appear."""
    query = AvailabilityQuery(start_date=TOMORROW, end_date=IN_3_DAYS, capacity=8)
    results = await check_availability(db, query)

    boat_ids = {r.boat_id for r in results}
    assert boat.id in boat_ids        # capacity 10 — included
    assert small_boat.id not in boat_ids  # capacity 4 — excluded


async def test_maintenance_boat_excluded(db: AsyncSession, boat: Boat):
    boat.status = BoatStatus.maintenance
    await db.commit()

    query = AvailabilityQuery(start_date=TOMORROW, end_date=IN_3_DAYS)
    results = await check_availability(db, query)

    assert len(results) == 0


async def test_partial_overlap_blocks(db: AsyncSession, boat: Boat, broker: Broker):
    """Query [day3, day7] overlaps reservation [day1, day5]."""
    res = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_5_DAYS,
        status=ReservationStatus.confirmed,
        total_price=Decimal("500.00"),
    )
    db.add(res)
    await db.commit()

    query = AvailabilityQuery(start_date=IN_3_DAYS, end_date=IN_7_DAYS)
    results = await check_availability(db, query)

    assert results[0].available is False


# ── is_boat_available ─────────────────────────────────────────────────────────


async def test_is_boat_available_true(db: AsyncSession, boat: Boat):
    result = await is_boat_available(db, boat.id, TOMORROW, IN_3_DAYS)
    assert result is True


async def test_is_boat_available_false_when_blocked(db: AsyncSession, boat: Boat, broker: Broker):
    res = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        status=ReservationStatus.option_held,
        total_price=Decimal("500.00"),
    )
    db.add(res)
    await db.commit()

    result = await is_boat_available(db, boat.id, TOMORROW, IN_3_DAYS)
    assert result is False
