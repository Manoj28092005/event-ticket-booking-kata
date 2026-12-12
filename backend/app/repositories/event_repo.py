"""SQLAlchemy repository for Event entities with row-level locking and composable search."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.event import Event
from app.services.event_filters import EventFilter


class SqlAlchemyEventRepository:
    """PostgreSQL-backed event repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, event_id: int) -> Event | None:
        stmt = select(Event).where(Event.id == event_id)
        return self._session.scalars(stmt).first()

    def get_by_id_for_update(self, event_id: int) -> Event | None:
        stmt = select(Event).where(Event.id == event_id).with_for_update()
        return self._session.scalars(stmt).first()

    def get_by_code(self, event_code: str) -> Event | None:
        normalized = event_code.strip().upper()
        stmt = select(Event).where(func.upper(Event.event_code) == normalized)
        return self._session.scalars(stmt).first()

    def create(
        self,
        *,
        event_code: str,
        title: str,
        description: str,
        category: str,
        venue: str,
        event_datetime: datetime,
        ticket_price: Decimal,
        total_seats: int,
        seats_available: int,
        created_by: int,
        now: datetime,
    ) -> Event:
        event = Event(
            event_code=event_code.strip().upper(),
            title=title,
            description=description,
            category=category,
            venue=venue,
            event_datetime=event_datetime,
            ticket_price=ticket_price,
            total_seats=total_seats,
            seats_available=seats_available,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        self._session.add(event)
        self._session.flush()
        self._session.refresh(event)
        return event

    def save(self, event: Event) -> Event:
        self._session.add(event)
        self._session.flush()
        self._session.refresh(event)
        return event

    def delete(self, event: Event) -> None:
        self._session.delete(event)
        self._session.flush()

    def search(self, filters: list[EventFilter]) -> list[Event]:
        stmt = select(Event)
        for flt in filters:
            stmt = stmt.where(flt.to_sqlalchemy(Event))
        stmt = stmt.order_by(Event.event_datetime.asc(), Event.id.asc())
        return list(self._session.scalars(stmt).all())
