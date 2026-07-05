import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ai_boats.database import Base


class BoatStatus(str, enum.Enum):
    available = "available"
    maintenance = "maintenance"
    inactive = "inactive"


class ReservationStatus(str, enum.Enum):
    option_held = "option_held"
    confirmed = "confirmed"
    deposit_paid = "deposit_paid"
    fully_paid = "fully_paid"
    completed = "completed"
    cancelled = "cancelled"


class OptionStatus(str, enum.Enum):
    active = "active"
    confirmed = "confirmed"
    expired = "expired"
    released = "released"


class PaymentMethod(str, enum.Enum):
    paypal = "paypal"
    bizum = "bizum"
    tpv = "tpv"
    cash = "cash"
    bank_transfer = "bank_transfer"


class PaymentStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    failed = "failed"
    refunded = "refunded"


class MessageDirection(str, enum.Enum):
    inbound = "inbound"
    outbound = "outbound"


class Boat(Base):
    __tablename__ = "boats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[BoatStatus] = mapped_column(
        Enum(BoatStatus), nullable=False, default=BoatStatus.available
    )
    description: Mapped[str | None] = mapped_column(Text)
    photos: Mapped[str | None] = mapped_column(Text)  # JSON list of URLs
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    reservations: Mapped[list["Reservation"]] = relationship(back_populates="boat")
    options: Mapped[list["Option"]] = relationship(back_populates="boat")


class Broker(Base):
    __tablename__ = "brokers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    telegram_chat_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.1"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    reservations: Mapped[list["Reservation"]] = relationship(back_populates="broker")
    options: Mapped[list["Option"]] = relationship(back_populates="broker")


class Patron(Base):
    __tablename__ = "patrons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    telegram_chat_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    license_info: Mapped[str | None] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    reservations: Mapped[list["Reservation"]] = relationship(back_populates="patron")


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    dni: Mapped[str | None] = mapped_column(String(20))
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str | None] = mapped_column(String(200))
    num_persons: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    reservations: Mapped[list["Reservation"]] = relationship(back_populates="client")


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    boat_id: Mapped[int] = mapped_column(ForeignKey("boats.id"), nullable=False)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id"))
    broker_id: Mapped[int | None] = mapped_column(ForeignKey("brokers.id"))
    patron_id: Mapped[int | None] = mapped_column(ForeignKey("patrons.id"))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus), nullable=False, default=ReservationStatus.option_held
    )
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    option_expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    boat: Mapped["Boat"] = relationship(back_populates="reservations")
    client: Mapped["Client | None"] = relationship(back_populates="reservations")
    broker: Mapped["Broker | None"] = relationship(back_populates="reservations")
    patron: Mapped["Patron | None"] = relationship(back_populates="reservations")
    payments: Mapped[list["Payment"]] = relationship(back_populates="reservation")
    option: Mapped["Option | None"] = relationship(back_populates="reservation", uselist=False)


class Option(Base):
    __tablename__ = "options"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reservation_id: Mapped[int | None] = mapped_column(ForeignKey("reservations.id"))
    broker_id: Mapped[int] = mapped_column(ForeignKey("brokers.id"), nullable=False)
    boat_id: Mapped[int] = mapped_column(ForeignKey("boats.id"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[OptionStatus] = mapped_column(
        Enum(OptionStatus), nullable=False, default=OptionStatus.active
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    reservation: Mapped["Reservation | None"] = relationship(back_populates="option")
    broker: Mapped["Broker"] = relationship(back_populates="options")
    boat: Mapped["Boat"] = relationship(back_populates="options")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reservation_id: Mapped[int] = mapped_column(ForeignKey("reservations.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    method: Mapped[PaymentMethod] = mapped_column(Enum(PaymentMethod), nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus), nullable=False, default=PaymentStatus.pending
    )
    reference: Mapped[str | None] = mapped_column(String(200))
    paypal_order_id: Mapped[str | None] = mapped_column(String(200))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    reservation: Mapped["Reservation"] = relationship(back_populates="payments")


class ConversationLog(Base):
    __tablename__ = "conversation_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    direction: Mapped[MessageDirection] = mapped_column(Enum(MessageDirection), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str | None] = mapped_column(String(100))
    ai_response: Mapped[str | None] = mapped_column(Text)
    reservation_id: Mapped[int | None] = mapped_column(ForeignKey("reservations.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
