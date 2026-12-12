"""PostgreSQL integration tests for SQLAlchemy models, repositories, and row-lock concurrency."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.clock import FakeClock
from app.core.config import get_settings
from app.core.database import Base
from app.core.email import InMemoryEmailSender
from app.repositories.booking_repo import SqlAlchemyBookingRepository
from app.repositories.event_repo import SqlAlchemyEventRepository
from app.repositories.otp_repo import SqlAlchemyOtpRepository
from app.repositories.user_repo import SqlAlchemyUserRepository
from app.schemas.booking import BookingCreate
from app.schemas.event import EventSearchParams
from app.services.booking_service import BookingService
from app.services.event_filters import build_event_filters
from app.services.exceptions import ValidationError


@pytest.fixture(scope="module")
def pg_engine():
    settings = get_settings()
    engine = create_engine(settings.test_database_url, pool_pre_ping=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(pg_engine):
    SessionLocal = sessionmaker(bind=pg_engine, autocommit=False, autoflush=False)
    session = SessionLocal()
    try:
        # Clean tables before each test
        session.execute(text("TRUNCATE TABLE bookings, otp_tokens, events, users RESTART IDENTITY CASCADE"))
        session.commit()
        yield session
    finally:
        session.close()


def test_postgres_repositories_crud_and_utc_timestamptz(db_session):
    now = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    user_repo = SqlAlchemyUserRepository(db_session)
    otp_repo = SqlAlchemyOtpRepository(db_session)
    event_repo = SqlAlchemyEventRepository(db_session)

    user = user_repo.create(
        name="Priya",
        email="priya@example.com",
        password_hash="hashed_pw",
        role="admin",
        is_verified=True,
        created_at=now,
    )
    db_session.commit()

    assert user.id is not None
    assert user.created_at.tzinfo is not None
    assert user.created_at.utcoffset() == timedelta(0)

    otp = otp_repo.create(
        user_id=user.id,
        email=user.email,
        otp_hash="a" * 64,
        purpose="email_verification",
        expires_at=now + timedelta(minutes=10),
        max_attempts=5,
        created_at=now,
    )
    db_session.commit()
    assert otp.expires_at.tzinfo is not None

    ev = event_repo.create(
        event_code="PG-101",
        title="Bangalore Jazz Fest",
        description="Evening jazz",
        category="Music",
        venue="Indiranagar Club",
        event_datetime=now + timedelta(days=3),
        ticket_price=Decimal("1250.00"),
        total_seats=100,
        seats_available=100,
        created_by=user.id,
        now=now,
    )
    db_session.commit()

    filters = build_event_filters(
        EventSearchParams(query="jazz", category="Music", max_price=Decimal("1500.00"))
    )
    found = event_repo.search(filters)
    assert len(found) == 1
    assert found[0].id == ev.id


def test_concurrent_bookings_never_oversell_seats(pg_engine):
    SessionLocal = sessionmaker(bind=pg_engine, autocommit=False, autoflush=False)
    now = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    clock = FakeClock(now)

    with SessionLocal() as seed_session:
        seed_session.execute(
            text("TRUNCATE TABLE bookings, otp_tokens, events, users RESTART IDENTITY CASCADE")
        )
        user_repo = SqlAlchemyUserRepository(seed_session)
        event_repo = SqlAlchemyEventRepository(seed_session)
        admin = user_repo.create(
            name="Admin",
            email="admin@example.com",
            password_hash="hash",
            role="admin",
            is_verified=True,
            created_at=now,
        )
        buyers = [
            user_repo.create(
                name=f"Buyer {i}",
                email=f"buyer{i}@example.com",
                password_hash="hash",
                role="user",
                is_verified=True,
                created_at=now,
            )
            for i in range(5)
        ]
        ev = event_repo.create(
            event_code="CONC-01",
            title="Limited Workshop",
            description="Only 4 seats",
            category="Tech",
            venue="Hall A",
            event_datetime=now + timedelta(days=1),
            ticket_price=Decimal("500.00"),
            total_seats=4,
            seats_available=4,
            created_by=admin.id,
            now=now,
        )
        seed_session.commit()
        buyer_ids = [b.id for b in buyers]
        event_id = ev.id

    def attempt_booking(uid: int) -> str:
        with SessionLocal() as session:
            try:
                booking_service = BookingService(
                    booking_repo=SqlAlchemyBookingRepository(session),
                    event_repo=SqlAlchemyEventRepository(session),
                    user_repo=SqlAlchemyUserRepository(session),
                    email_sender=InMemoryEmailSender(),
                    clock=clock,
                )
                booking_service.book_event(
                    event_id=event_id,
                    user_id=uid,
                    payload=BookingCreate(tickets=2),
                )
                session.commit()
                return "booked"
            except ValidationError:
                session.rollback()
                return "rejected"

    with ThreadPoolExecutor(max_workers=5) as pool:
        outcomes = list(pool.map(attempt_booking, buyer_ids))

    assert outcomes.count("booked") == 2
    assert outcomes.count("rejected") == 3

    with SessionLocal() as verify_session:
        ev_after = SqlAlchemyEventRepository(verify_session).get_by_id(event_id)
        assert ev_after is not None
        assert ev_after.seats_available == 0
