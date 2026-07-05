from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.database import get_db
from ai_boats.models import Boat, Broker, Client, Option, Patron, Reservation
from ai_boats.schemas import (
    BoatCreate,
    BoatOut,
    BoatUpdate,
    BrokerCreate,
    BrokerOut,
    BrokerUpdate,
    ClientCreate,
    ClientOut,
    OptionCreate,
    OptionOut,
    PatronCreate,
    PatronOut,
    PatronUpdate,
    ReservationCreate,
    ReservationOut,
    ReservationUpdate,
)
from ai_boats.services.option import create_option
from ai_boats.services.reservation import create_reservation, update_reservation_status

router = APIRouter()


# ── Boats ─────────────────────────────────────────────────────────────────────

@router.get("/boats", response_model=list[BoatOut])
async def list_boats(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Boat).order_by(Boat.id))
    return result.scalars().all()


@router.post("/boats", response_model=BoatOut, status_code=201)
async def create_boat(data: BoatCreate, db: AsyncSession = Depends(get_db)):
    boat = Boat(**data.model_dump())
    db.add(boat)
    await db.commit()
    await db.refresh(boat)
    return boat


@router.patch("/boats/{boat_id}", response_model=BoatOut)
async def update_boat(boat_id: int, data: BoatUpdate, db: AsyncSession = Depends(get_db)):
    boat = await db.get(Boat, boat_id)
    if not boat:
        raise HTTPException(status_code=404, detail="Boat not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(boat, field, value)
    await db.commit()
    await db.refresh(boat)
    return boat


# ── Brokers ───────────────────────────────────────────────────────────────────

@router.get("/brokers", response_model=list[BrokerOut])
async def list_brokers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Broker).where(Broker.active == True))  # noqa: E712
    return result.scalars().all()


@router.post("/brokers", response_model=BrokerOut, status_code=201)
async def create_broker(data: BrokerCreate, db: AsyncSession = Depends(get_db)):
    broker = Broker(**data.model_dump())
    db.add(broker)
    await db.commit()
    await db.refresh(broker)
    return broker


@router.patch("/brokers/{broker_id}", response_model=BrokerOut)
async def update_broker(broker_id: int, data: BrokerUpdate, db: AsyncSession = Depends(get_db)):
    broker = await db.get(Broker, broker_id)
    if not broker:
        raise HTTPException(status_code=404, detail="Broker not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(broker, field, value)
    await db.commit()
    await db.refresh(broker)
    return broker


# ── Patrons ───────────────────────────────────────────────────────────────────

@router.get("/patrons", response_model=list[PatronOut])
async def list_patrons(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Patron).where(Patron.active == True))  # noqa: E712
    return result.scalars().all()


@router.post("/patrons", response_model=PatronOut, status_code=201)
async def create_patron(data: PatronCreate, db: AsyncSession = Depends(get_db)):
    patron = Patron(**data.model_dump())
    db.add(patron)
    await db.commit()
    await db.refresh(patron)
    return patron


@router.patch("/patrons/{patron_id}", response_model=PatronOut)
async def update_patron(patron_id: int, data: PatronUpdate, db: AsyncSession = Depends(get_db)):
    patron = await db.get(Patron, patron_id)
    if not patron:
        raise HTTPException(status_code=404, detail="Patron not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(patron, field, value)
    await db.commit()
    await db.refresh(patron)
    return patron


# ── Clients ───────────────────────────────────────────────────────────────────

@router.get("/clients", response_model=list[ClientOut])
async def list_clients(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Client).order_by(Client.id.desc()))
    return result.scalars().all()


@router.post("/clients", response_model=ClientOut, status_code=201)
async def create_client(data: ClientCreate, db: AsyncSession = Depends(get_db)):
    client = Client(**data.model_dump())
    db.add(client)
    await db.commit()
    await db.refresh(client)
    return client


# ── Reservations ──────────────────────────────────────────────────────────────

@router.get("/reservations", response_model=list[ReservationOut])
async def list_reservations(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Reservation).order_by(Reservation.start_date))
    return result.scalars().all()


@router.post("/reservations", response_model=ReservationOut, status_code=201)
async def new_reservation(data: ReservationCreate, db: AsyncSession = Depends(get_db)):
    return await create_reservation(db, data)


@router.patch("/reservations/{res_id}", response_model=ReservationOut)
async def patch_reservation(
    res_id: int, data: ReservationUpdate, db: AsyncSession = Depends(get_db)
):
    return await update_reservation_status(db, res_id, data)


# ── Options ───────────────────────────────────────────────────────────────────

@router.get("/options", response_model=list[OptionOut])
async def list_options(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Option).order_by(Option.created_at.desc()))
    return result.scalars().all()


@router.post("/options", response_model=OptionOut, status_code=201)
async def new_option(data: OptionCreate, db: AsyncSession = Depends(get_db)):
    return await create_option(db, data)


# ── Telegram webhook management ───────────────────────────────────────────────

@router.post("/telegram/set-webhook")
async def admin_set_telegram_webhook():
    """Register the Telegram webhook URL. Call once after deployment."""
    from ai_boats.config import settings
    from ai_boats.telegram.client import set_webhook

    webhook_url = f"{settings.base_url}/webhooks/telegram"
    result = await set_webhook(webhook_url)
    return result


@router.get("/telegram/webhook-info")
async def admin_telegram_webhook_info():
    from ai_boats.telegram.client import get_webhook_info

    return await get_webhook_info()


@router.delete("/telegram/webhook")
async def admin_delete_telegram_webhook():
    from ai_boats.telegram.client import delete_webhook

    return await delete_webhook()
