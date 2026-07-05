import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.database import get_db
from ai_boats.schemas import PaymentCreate, PaymentOut
from ai_boats.services.payment import create_paypal_order, confirm_manual_payment

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/paypal/create", response_model=dict)
async def create_payment_link(data: PaymentCreate, db: AsyncSession = Depends(get_db)):
    order = await create_paypal_order(db, data)
    return order


@router.post("/manual", response_model=PaymentOut)
async def record_manual_payment(data: PaymentCreate, db: AsyncSession = Depends(get_db)):
    return await confirm_manual_payment(db, data)
