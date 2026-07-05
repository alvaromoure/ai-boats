from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from ai_boats.models import (
    BoatStatus,
    MessageDirection,
    OptionStatus,
    PaymentMethod,
    PaymentStatus,
    ReservationStatus,
)


# ── Boat ──────────────────────────────────────────────────────────────────────

class BoatBase(BaseModel):
    name: str
    type: str
    capacity: int
    base_price: Decimal
    status: BoatStatus = BoatStatus.available
    description: str | None = None
    photos: str | None = None


class BoatCreate(BoatBase):
    pass


class BoatUpdate(BaseModel):
    name: str | None = None
    type: str | None = None
    capacity: int | None = None
    base_price: Decimal | None = None
    status: BoatStatus | None = None
    description: str | None = None
    photos: str | None = None


class BoatOut(BoatBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


# ── Broker ────────────────────────────────────────────────────────────────────

class BrokerCreate(BaseModel):
    name: str
    phone: str
    commission_rate: Decimal = Decimal("0.1")
    telegram_chat_id: str | None = None


class BrokerUpdate(BaseModel):
    telegram_chat_id: str | None = None
    active: bool | None = None


class BrokerOut(BrokerCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    active: bool
    created_at: datetime


# ── Patron ────────────────────────────────────────────────────────────────────

class PatronCreate(BaseModel):
    name: str
    phone: str
    license_info: str | None = None
    telegram_chat_id: str | None = None


class PatronUpdate(BaseModel):
    telegram_chat_id: str | None = None
    active: bool | None = None


class PatronOut(PatronCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    active: bool
    created_at: datetime


# ── Client ────────────────────────────────────────────────────────────────────

class ClientCreate(BaseModel):
    name: str
    phone: str
    dni: str | None = None
    email: str | None = None
    num_persons: int | None = None


class ClientOut(ClientCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


# ── Reservation ───────────────────────────────────────────────────────────────

class ReservationCreate(BaseModel):
    boat_id: int
    start_date: date
    end_date: date
    total_price: Decimal
    client_id: int | None = None
    broker_id: int | None = None
    patron_id: int | None = None
    notes: str | None = None


class ReservationUpdate(BaseModel):
    status: ReservationStatus | None = None
    client_id: int | None = None
    patron_id: int | None = None
    notes: str | None = None


class ReservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    boat_id: int
    client_id: int | None
    broker_id: int | None
    patron_id: int | None
    start_date: date
    end_date: date
    status: ReservationStatus
    total_price: Decimal
    paid_amount: Decimal
    option_expires_at: datetime | None
    notes: str | None
    created_at: datetime


# ── Option ────────────────────────────────────────────────────────────────────

class OptionCreate(BaseModel):
    broker_id: int
    boat_id: int
    start_date: date
    end_date: date
    notes: str | None = None


class OptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    reservation_id: int | None
    broker_id: int
    boat_id: int
    start_date: date
    end_date: date
    expires_at: datetime
    status: OptionStatus
    notes: str | None
    created_at: datetime


# ── Payment ───────────────────────────────────────────────────────────────────

class PaymentCreate(BaseModel):
    reservation_id: int
    amount: Decimal
    method: PaymentMethod
    reference: str | None = None
    notes: str | None = None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    reservation_id: int
    amount: Decimal
    method: PaymentMethod
    status: PaymentStatus
    reference: str | None
    paypal_order_id: str | None
    confirmed_at: datetime | None
    created_at: datetime


# ── Availability ──────────────────────────────────────────────────────────────

class AvailabilityQuery(BaseModel):
    start_date: date
    end_date: date
    capacity: int | None = None


class AvailabilityResult(BaseModel):
    boat_id: int
    boat_name: str
    available: bool
    base_price: Decimal


# ── WhatsApp webhook ──────────────────────────────────────────────────────────

class WhatsAppMessage(BaseModel):
    from_: str
    body: str
    message_id: str
    timestamp: str
