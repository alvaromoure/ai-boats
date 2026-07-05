"""Tests for payment confirmation and reservation status transitions."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.models import Boat, Broker, PaymentMethod, Reservation, ReservationStatus
from ai_boats.schemas import PaymentCreate
from ai_boats.services.payment import confirm_manual_payment

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
IN_3_DAYS = TODAY + timedelta(days=3)


async def _make_reservation(db, boat, broker, total: Decimal) -> Reservation:
    res = Reservation(
        boat_id=boat.id,
        broker_id=broker.id,
        start_date=TOMORROW,
        end_date=IN_3_DAYS,
        status=ReservationStatus.confirmed,
        total_price=total,
        paid_amount=Decimal("0"),
    )
    db.add(res)
    await db.commit()
    await db.refresh(res)
    return res


# ── confirm_manual_payment ────────────────────────────────────────────────────


async def test_payment_recorded_and_paid_amount_updated(
    db: AsyncSession, boat: Boat, broker: Broker
):
    res = await _make_reservation(db, boat, broker, Decimal("1000.00"))

    data = PaymentCreate(
        reservation_id=res.id,
        amount=Decimal("400.00"),
        method=PaymentMethod.cash,
    )
    payment = await confirm_manual_payment(db, data)

    assert payment.id is not None
    assert payment.amount == Decimal("400.00")

    await db.refresh(res)
    assert res.paid_amount == Decimal("400.00")


async def test_payment_on_nonexistent_reservation_raises_404(db: AsyncSession):
    from fastapi import HTTPException

    data = PaymentCreate(
        reservation_id=9999,
        amount=Decimal("500.00"),
        method=PaymentMethod.cash,
    )
    with pytest.raises(HTTPException) as exc_info:
        await confirm_manual_payment(db, data)

    assert exc_info.value.status_code == 404


async def test_50pct_payment_sets_deposit_paid(
    db: AsyncSession, boat: Boat, broker: Broker
):
    total = Decimal("1000.00")
    res = await _make_reservation(db, boat, broker, total)

    data = PaymentCreate(
        reservation_id=res.id,
        amount=Decimal("500.00"),  # exactly 50 %
        method=PaymentMethod.bizum,
    )
    await confirm_manual_payment(db, data)

    await db.refresh(res)
    assert res.status == ReservationStatus.deposit_paid


async def test_full_payment_sets_fully_paid(
    db: AsyncSession, boat: Boat, broker: Broker
):
    total = Decimal("1000.00")
    res = await _make_reservation(db, boat, broker, total)

    data = PaymentCreate(
        reservation_id=res.id,
        amount=Decimal("1000.00"),
        method=PaymentMethod.tpv,
    )
    await confirm_manual_payment(db, data)

    await db.refresh(res)
    assert res.status == ReservationStatus.fully_paid


async def test_partial_payment_below_50pct_keeps_confirmed(
    db: AsyncSession, boat: Boat, broker: Broker
):
    total = Decimal("1000.00")
    res = await _make_reservation(db, boat, broker, total)

    data = PaymentCreate(
        reservation_id=res.id,
        amount=Decimal("300.00"),  # 30 % — below deposit threshold
        method=PaymentMethod.cash,
    )
    await confirm_manual_payment(db, data)

    await db.refresh(res)
    assert res.status == ReservationStatus.confirmed


async def test_two_partial_payments_accumulate(
    db: AsyncSession, boat: Boat, broker: Broker
):
    total = Decimal("1000.00")
    res = await _make_reservation(db, boat, broker, total)

    for amount in (Decimal("400.00"), Decimal("600.00")):
        data = PaymentCreate(
            reservation_id=res.id,
            amount=amount,
            method=PaymentMethod.cash,
        )
        await confirm_manual_payment(db, data)

    await db.refresh(res)
    assert res.paid_amount == Decimal("1000.00")
    assert res.status == ReservationStatus.fully_paid


# ── HTTP layer ────────────────────────────────────────────────────────────────


async def test_record_manual_payment_via_api(
    client, boat: Boat, broker: Broker, db: AsyncSession
):
    res = await _make_reservation(db, boat, broker, Decimal("800.00"))

    resp = await client.post(
        "/payments/manual",
        json={
            "reservation_id": res.id,
            "amount": "800.00",
            "method": "cash",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "confirmed"
    assert Decimal(body["amount"]) == Decimal("800.00")
