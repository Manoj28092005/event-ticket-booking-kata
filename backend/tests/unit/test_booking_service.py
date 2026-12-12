"""Unit tests for BookingService (Slice 5)."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core.clock import FakeClock
from app.core.email import InMemoryEmailSender
from app.schemas.booking import BookingCreate
from app.services.booking_service import BookingService
from app.services.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from tests.unit.test_auth_service import InMemoryUserRepository
from tests.unit.test_event_service import FakeEvent, InMemoryEventRepository


@dataclass
class FakeBooking:
    id: int
    user_id: int
    event_id: int
    tickets: int
    ticket_price_at_booking: Decimal
    total_price: Decimal
    status: str
    booked_at: datetime
    cancelled_at: datetime | None


class TrackingEventRepository(InMemoryEventRepository):
    def __init__(self) -> None:
        super().__init__()
        self.locked_event_ids: list[int] = []

    def get_by_id_for_update(self, event_id: int) -> FakeEvent | None:
        self.locked_event_ids.append(event_id)
        return self.get_by_id(event_id)


class InMemoryBookingRepository:
    def __init__(self) -> None:
        self.bookings: list[FakeBooking] = []
        self._next_id = 1

    def create(
        self,
        *,
        user_id: int,
        event_id: int,
        tickets: int,
        ticket_price_at_booking: Decimal,
        total_price: Decimal,
        status: str,
        booked_at: datetime,
    ) -> FakeBooking:
        booking = FakeBooking(
            id=self._next_id,
            user_id=user_id,
            event_id=event_id,
            tickets=tickets,
            ticket_price_at_booking=ticket_price_at_booking,
            total_price=total_price,
            status=status,
            booked_at=booked_at,
            cancelled_at=None,
        )
        self._next_id += 1
        self.bookings.append(booking)
        return booking

    def get_by_id(self, booking_id: int) -> FakeBooking | None:
        return next((b for b in self.bookings if b.id == booking_id), None)

    def get_by_id_for_update(self, booking_id: int) -> FakeBooking | None:
        return self.get_by_id(booking_id)

    def list_by_user(self, user_id: int) -> list[FakeBooking]:
        return [b for b in self.bookings if b.user_id == user_id]

    def save(self, booking: FakeBooking) -> FakeBooking:
        return booking


def _setup(hours_until_event: int = 24, seats: int = 10, price: str = "500.00"):
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    event_repo = TrackingEventRepository()
    booking_repo = InMemoryBookingRepository()
    user_repo = InMemoryUserRepository()
    email_sender = InMemoryEmailSender()
    buyer = user_repo.create(
        name="Buyer One",
        email="buyer@example.com",
        password_hash="hashed",
        role="user",
        is_verified=True,
        created_at=clock.now_utc(),
    )
    event = event_repo.create(
        event_code="EVT-BOOK-1",
        title="Live Concert",
        description="Music",
        category="Music",
        venue="Stadium",
        event_datetime=clock.now_utc() + timedelta(hours=hours_until_event),
        ticket_price=Decimal(price),
        total_seats=seats,
        seats_available=seats,
        created_by=1,
        now=clock.now_utc(),
    )
    service = BookingService(
        booking_repo=booking_repo,
        event_repo=event_repo,
        user_repo=user_repo,
        email_sender=email_sender,
        clock=clock,
    )
    return service, event_repo, booking_repo, event, clock, buyer, email_sender


def test_book_tickets_decrements_seats_locks_row_and_computes_total_price():
    service, event_repo, _, event, clock, buyer, email_sender = _setup(seats=10, price="750.50")

    booking = service.book_event(
        event_id=event.id,
        user_id=buyer.id,
        payload=BookingCreate(tickets=3),
    )

    assert booking.tickets == 3
    assert booking.ticket_price_at_booking == Decimal("750.50")
    assert booking.total_price == Decimal("2251.50")
    assert booking.status == "confirmed"
    assert booking.booked_at == clock.now_utc()
    assert event.seats_available == 7
    assert event.id in event_repo.locked_event_ids
    assert len(email_sender.sent_messages) == 1
    conf_msg = email_sender.sent_messages[0]
    assert conf_msg.to_email == "buyer@example.com"
    assert "confirmed" in conf_msg.subject.lower()
    assert "EVT-BOOK-1" in conf_msg.subject
    assert "3" in conf_msg.body
    assert "2251.50" in conf_msg.body


def test_book_more_tickets_than_available_raises_validation_error():
    service, _, _, event, _, buyer, email_sender = _setup(seats=2)

    with pytest.raises(ValidationError, match="seats"):
        service.book_event(
            event_id=event.id,
            user_id=buyer.id,
            payload=BookingCreate(tickets=3),
        )
    assert event.seats_available == 2
    assert len(email_sender.sent_messages) == 0


def test_book_past_or_current_event_raises_validation_error():
    service, _, _, event, _, buyer, email_sender = _setup(hours_until_event=0)

    with pytest.raises(ValidationError, match="past"):
        service.book_event(
            event_id=event.id,
            user_id=buyer.id,
            payload=BookingCreate(tickets=1),
        )
    assert len(email_sender.sent_messages) == 0


def test_book_missing_event_raises_not_found():
    service, _, _, _, _, buyer, email_sender = _setup()
    with pytest.raises(NotFoundError):
        service.book_event(
            event_id=999,
            user_id=buyer.id,
            payload=BookingCreate(tickets=1),
        )
    assert len(email_sender.sent_messages) == 0


def test_cancel_booking_by_owner_restores_seats_and_cannot_cancel_twice():
    service, event_repo, _, event, clock, buyer, email_sender = _setup(seats=10)
    booking = service.book_event(
        event_id=event.id,
        user_id=buyer.id,
        payload=BookingCreate(tickets=4),
    )
    assert event.seats_available == 6

    clock.advance(hours=1)
    cancelled = service.cancel_booking(booking_id=booking.id, user_id=buyer.id)
    assert cancelled.status == "cancelled"
    assert cancelled.cancelled_at == clock.now_utc()
    assert event.seats_available == 10
    assert event_repo.locked_event_ids.count(event.id) == 2
    assert len(email_sender.sent_messages) == 2
    cancel_msg = email_sender.sent_messages[1]
    assert cancel_msg.to_email == "buyer@example.com"
    assert "cancelled" in cancel_msg.subject.lower()
    assert "EVT-BOOK-1" in cancel_msg.subject
    assert str(booking.id) in cancel_msg.body

    with pytest.raises(ConflictError, match="already cancelled"):
        service.cancel_booking(booking_id=booking.id, user_id=buyer.id)
    assert len(email_sender.sent_messages) == 2


def test_cancel_booking_by_non_owner_raises_forbidden():
    service, _, _, event, _, buyer, email_sender = _setup(seats=10)
    booking = service.book_event(
        event_id=event.id,
        user_id=buyer.id,
        payload=BookingCreate(tickets=2),
    )

    with pytest.raises(ForbiddenError, match="owner"):
        service.cancel_booking(booking_id=booking.id, user_id=99)
    assert event.seats_available == 8
    assert len(email_sender.sent_messages) == 1


def test_cancel_booking_after_event_datetime_raises_validation_error():
    service, _, _, event, clock, buyer, email_sender = _setup(hours_until_event=2, seats=10)
    booking = service.book_event(
        event_id=event.id,
        user_id=buyer.id,
        payload=BookingCreate(tickets=2),
    )

    clock.advance(hours=2)
    with pytest.raises(ValidationError, match="started|passed"):
        service.cancel_booking(booking_id=booking.id, user_id=buyer.id)
    assert event.seats_available == 8
    assert len(email_sender.sent_messages) == 1
