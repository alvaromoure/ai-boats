import logging
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.config import settings
from ai_boats.models import Payment, PaymentMethod, PaymentStatus, Reservation, ReservationStatus
from ai_boats.schemas import PaymentCreate

logger = logging.getLogger(__name__)


async def confirm_manual_payment(db: AsyncSession, data: PaymentCreate) -> Payment:
    reservation = await db.get(Reservation, data.reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    payment = Payment(
        reservation_id=data.reservation_id,
        amount=data.amount,
        method=data.method,
        reference=data.reference,
        notes=data.notes,
        status=PaymentStatus.confirmed,
        confirmed_at=datetime.now(tz=timezone.utc),
    )
    db.add(payment)

    reservation.paid_amount = (reservation.paid_amount or Decimal("0")) + data.amount
    _update_reservation_payment_status(reservation)

    await db.commit()
    await db.refresh(payment)
    return payment


async def create_paypal_order(db: AsyncSession, data: PaymentCreate) -> dict:
    reservation = await db.get(Reservation, data.reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if not settings.paypal_client_id or not settings.paypal_client_secret:
        raise HTTPException(status_code=503, detail="PayPal not configured")

    import paypalrestsdk

    paypalrestsdk.configure(
        {
            "mode": settings.paypal_mode,
            "client_id": settings.paypal_client_id,
            "client_secret": settings.paypal_client_secret,
        }
    )

    order = paypalrestsdk.Payment(
        {
            "intent": "sale",
            "payer": {"payment_method": "paypal"},
            "transactions": [
                {
                    "amount": {
                        "total": str(data.amount),
                        "currency": "EUR",
                    },
                    "description": f"Boat reservation #{data.reservation_id}",
                }
            ],
            "redirect_urls": {
                "return_url": f"{settings.base_url}/payments/paypal/success",
                "cancel_url": f"{settings.base_url}/payments/paypal/cancel",
            },
        }
    )

    if not order.create():
        logger.error("PayPal order creation failed: %s", order.error)
        raise HTTPException(status_code=502, detail="PayPal order creation failed")

    payment = Payment(
        reservation_id=data.reservation_id,
        amount=data.amount,
        method=PaymentMethod.paypal,
        paypal_order_id=order.id,
        status=PaymentStatus.pending,
    )
    db.add(payment)
    await db.commit()

    approval_url = next(
        (link.href for link in order.links if link.rel == "approval_url"), None
    )
    return {"order_id": order.id, "approval_url": approval_url}


async def handle_paypal_capture(payload: dict) -> None:
    from ai_boats.database import async_session_factory

    order_id = payload.get("resource", {}).get("id")
    if not order_id:
        return

    async with async_session_factory() as db:
        from sqlalchemy import select

        result = await db.execute(
            select(Payment).where(Payment.paypal_order_id == order_id)
        )
        payment = result.scalar_one_or_none()
        if not payment:
            logger.warning("Received PayPal capture for unknown order: %s", order_id)
            return

        payment.status = PaymentStatus.confirmed
        payment.confirmed_at = datetime.now(tz=timezone.utc)

        reservation = await db.get(Reservation, payment.reservation_id)
        if reservation:
            reservation.paid_amount = (reservation.paid_amount or Decimal("0")) + payment.amount
            _update_reservation_payment_status(reservation)

        await db.commit()


def _update_reservation_payment_status(reservation: Reservation) -> None:
    if reservation.paid_amount >= reservation.total_price:
        reservation.status = ReservationStatus.fully_paid
    elif reservation.paid_amount >= reservation.total_price * Decimal("0.5"):
        reservation.status = ReservationStatus.deposit_paid
