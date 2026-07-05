"""Tests for reservation creation and status updates."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Boat, Broker, Reservation, ReservationStatus
from ai_boats.schemas import ReservationCreate, ReservationUpdate
from ai_boats.services.reservation import create_reservation, update_reservation_status

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
IN_3_DAYS = TODAY + timedelta(days=3)
IN_5_DAYS = TODAY + timedelta(days=5)


# ── Service layer ─────────────────────────────────────────────────────────────


async def test_create_reservation_success(db: AsyncSession, boat: Boat, broker: Broker):
    data = ReservationCreate(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        total_price=Decimal("1500.00"),
    )
    res = await create_reservation(db, data)

    assert res.id is not None
    assert res.boat_id == boat.id
    assert res.status == ReservationStatus.option_held
    assert res.paid_amount == Decimal("0")


async def test_create_reservation_conflict_raises_409(
    db: AsyncSession, boat: Boat, broker: Broker
):
    from fastapi import HTTPException

    # First reservation occupies the slot
    existing = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        status=ReservationStatus.confirmed,
        total_price=Decimal("1500.00"),
    )
    db.add(existing)
    await db.commit()

    data = ReservationCreate(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        total_price=Decimal("1500.00"),
    )
    with pytest.raises(HTTPException) as exc_info:
        await create_reservation(db, data)

    assert exc_info.value.status_code == 409


async def test_update_reservation_status(db: AsyncSession, boat: Boat, broker: Broker):
    res = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        status=ReservationStatus.option_held,
        total_price=Decimal("1500.00"),
    )
    db.add(res)
    await db.commit()
    await db.refresh(res)

    update = ReservationUpdate(status=ReservationStatus.confirmed)
    updated = await update_reservation_status(db, res.id, update)

    assert updated.status == ReservationStatus.confirmed


async def test_update_nonexistent_reservation_raises_404(db: AsyncSession):
    from fastapi import HTTPException

    update = ReservationUpdate(status=ReservationStatus.confirmed)
    with pytest.raises(HTTPException) as exc_info:
        await update_reservation_status(db, 9999, update)

    assert exc_info.value.status_code == 404


# ── HTTP layer ────────────────────────────────────────────────────────────────


async def test_create_reservation_via_api(
    client: AsyncClient, boat: Boat, broker: Broker
):
    resp = await client.post(
        "/admin/reservations",
        json={
            "boat_id": boat.id,
            "broker_id": broker.id,
            "start_date": str(TOMORROW),
            "end_date": str(IN_3_DAYS),
            "total_price": "1500.00",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "option_held"
    assert body["boat_id"] == boat.id


async def test_create_reservation_conflict_via_api(
    client: AsyncClient, boat: Boat, broker: Broker
):
    payload = {
        "boat_id": boat.id,
        "broker_id": broker.id,
        "start_date": str(TOMORROW),
        "end_date": str(IN_3_DAYS),
        "total_price": "1500.00",
    }
    resp1 = await client.post("/admin/reservations", json=payload)
    assert resp1.status_code == 201

    resp2 = await client.post("/admin/reservations", json=payload)
    assert resp2.status_code == 409


async def test_patch_reservation_via_api(
    client: AsyncClient, boat: Boat, broker: Broker
):
    create_resp = await client.post(
        "/admin/reservations",
        json={
            "boat_id": boat.id,
            "broker_id": broker.id,
            "start_date": str(TOMORROW),
            "end_date": str(IN_3_DAYS),
            "total_price": "1500.00",
        },
    )
    res_id = create_resp.json()["id"]

    patch_resp = await client.patch(
        f"/admin/reservations/{res_id}",
        json={"status": "confirmed"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "confirmed"
