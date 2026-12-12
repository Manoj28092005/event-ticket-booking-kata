"""SQLAlchemy repository for Booking entities."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.booking import Booking


class SqlAlchemyBookingRepository:
    """PostgreSQL-backed booking repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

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
    ) -> Booking:
        booking = Booking(
            user_id=user_id,
            event_id=event_id,
            tickets=tickets,
            ticket_price_at_booking=ticket_price_at_booking,
            total_price=total_price,
            status=status,
            booked_at=booked_at,
            cancelled_at=None,
        )
        self._session.add(booking)
        self._session.flush()
        self._session.refresh(booking)
        return self.get_by_id(booking.id) or booking

    def get_by_id(self, booking_id: int) -> Booking | None:
        stmt = (
            select(Booking)
            .options(joinedload(Booking.event))
            .where(Booking.id == booking_id)
        )
        return self._session.scalars(stmt).first()

    def get_by_id_for_update(self, booking_id: int) -> Booking | None:
        stmt = (
            select(Booking)
            .where(Booking.id == booking_id)
            .with_for_update()
        )
        return self._session.scalars(stmt).first()

    def list_by_user(self, user_id: int) -> list[Booking]:
        stmt = (
            select(Booking)
            .options(joinedload(Booking.event))
            .where(Booking.user_id == user_id)
            .order_by(Booking.booked_at.desc(), Booking.id.desc())
        )
        return list(self._session.scalars(stmt).all())

    def save(self, booking: Booking) -> Booking:
        self._session.add(booking)
        self._session.flush()
        self._session.refresh(booking)
        return self.get_by_id(booking.id) or booking
