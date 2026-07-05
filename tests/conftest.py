"""
Shared fixtures for all tests.

Uses an in-memory SQLite database (via aiosqlite) so tests run without
a real Postgres instance. The FastAPI get_db dependency is overridden
to use the same session, so HTTP-level tests and service-level tests
share the same transaction state.
"""
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from ai_boats.database import Base, get_db
from ai_boats.main import app
from ai_boats.models import Boat, BoatStatus, Broker, Client, Patron

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


# ── Database fixtures ─────────────────────────────────────────────────────────


@pytest.fixture()
async def engine():
    eng = create_async_engine(TEST_DB_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest.fixture()
async def db(engine) -> AsyncSession:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest.fixture()
async def client(db: AsyncSession) -> AsyncClient:
    """FastAPI test client with get_db overridden to use the test session."""

    async def _override_get_db():
        yield db

    app.dependency_overrides[get_db] = _override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ── Model factories ───────────────────────────────────────────────────────────


@pytest.fixture()
async def boat(db: AsyncSession) -> Boat:
    b = Boat(
        name="Sea Breeze",
        type="catamaran",
        capacity=10,
        base_price=Decimal("500.00"),
        status=BoatStatus.available,
    )
    db.add(b)
    await db.commit()
    await db.refresh(b)
    return b


@pytest.fixture()
async def small_boat(db: AsyncSession) -> Boat:
    b = Boat(
        name="Tiny Sailor",
        type="lancha",
        capacity=4,
        base_price=Decimal("200.00"),
        status=BoatStatus.available,
    )
    db.add(b)
    await db.commit()
    await db.refresh(b)
    return b


@pytest.fixture()
async def broker(db: AsyncSession) -> Broker:
    br = Broker(
        name="Test Broker",
        phone="+34600000001",
        telegram_chat_id="111111",
    )
    db.add(br)
    await db.commit()
    await db.refresh(br)
    return br


@pytest.fixture()
async def patron(db: AsyncSession) -> Patron:
    p = Patron(
        name="Test Patron",
        phone="+34600000002",
        telegram_chat_id="222222",
    )
    db.add(p)
    await db.commit()
    await db.refresh(p)
    return p


@pytest.fixture()
async def test_client_record(db: AsyncSession) -> Client:
    c = Client(name="John Doe", phone="+34600000003", num_persons=4)
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c
