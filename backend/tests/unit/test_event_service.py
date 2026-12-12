"""Unit tests for EventService and composable EventSearch filters (Slice 4)."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core.clock import FakeClock
from app.schemas.event import EventCreate, EventSearchParams, EventUpdate
from app.services.event_filters import (
    CategoryFilter,
    DateFromFilter,
    DateToFilter,
    KeywordFilter,
    MaxPriceFilter,
    OnlyAvailableFilter,
    build_event_filters,
)
from app.services.event_service import EventService
from app.services.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)


@dataclass
class FakeEvent:
    id: int
    event_code: str
    title: str
    description: str
    category: str
    venue: str
    event_datetime: datetime
    ticket_price: Decimal
    total_seats: int
    seats_available: int
    created_by: int
    created_at: datetime
    updated_at: datetime


class InMemoryEventRepository:
    def __init__(self) -> None:
        self.events: list[FakeEvent] = []
        self._next_id = 1

    def get_by_id(self, event_id: int) -> FakeEvent | None:
        return next((e for e in self.events if e.id == event_id), None)

    def get_by_id_for_update(self, event_id: int) -> FakeEvent | None:
        return self.get_by_id(event_id)

    def get_by_code(self, event_code: str) -> FakeEvent | None:
        normalized = event_code.strip().upper()
        return next((e for e in self.events if e.event_code == normalized), None)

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
    ) -> FakeEvent:
        ev = FakeEvent(
            id=self._next_id,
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
        self._next_id += 1
        self.events.append(ev)
        return ev

    def save(self, event: FakeEvent) -> FakeEvent:
        return event

    def delete(self, event: FakeEvent) -> None:
        self.events = [e for e in self.events if e.id != event.id]

    def search(self, filters: list) -> list[FakeEvent]:
        results = [e for e in self.events if all(f.matches(e) for f in filters)]
        return sorted(results, key=lambda e: e.event_datetime)


def _build_service():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    repo = InMemoryEventRepository()
    return EventService(event_repo=repo, clock=clock), repo, clock


def test_admin_can_create_event_with_unique_code():
    service, _, clock = _build_service()
    future = clock.now_utc() + timedelta(days=5)

    created = service.create_event(
        payload=EventCreate(
            event_code="EVT-101",
            title="Arijit Singh Live",
            description="Concert night in Bengaluru",
            category="Music",
            venue="Palace Grounds",
            event_datetime=future,
            ticket_price=Decimal("1499.00"),
            total_seats=200,
        ),
        actor_id=1,
        actor_role="admin",
    )

    assert created.event_code == "EVT-101"
    assert created.seats_available == 200
    assert created.ticket_price == Decimal("1499.00")


def test_non_admin_cannot_create_update_or_delete_event():
    service, _, clock = _build_service()
    future = clock.now_utc() + timedelta(days=5)
    payload = EventCreate(
        event_code="EVT-102",
        title="Tech Summit",
        description="Annual developer conference",
        category="Tech",
        venue="KTPO",
        event_datetime=future,
        ticket_price=Decimal("999.00"),
        total_seats=100,
    )

    with pytest.raises(ForbiddenError):
        service.create_event(payload=payload, actor_id=2, actor_role="user")

    created = service.create_event(payload=payload, actor_id=1, actor_role="admin")

    with pytest.raises(ForbiddenError):
        service.update_event(
            event_id=created.id,
            payload=EventUpdate(title="Hacked"),
            actor_role="user",
        )

    with pytest.raises(ForbiddenError):
        service.delete_event(event_id=created.id, actor_role="user")


def test_duplicate_event_code_on_create_and_update_raises_conflict():
    service, _, clock = _build_service()
    future = clock.now_utc() + timedelta(days=3)

    e1 = service.create_event(
        payload=EventCreate(
            event_code="EVT-001",
            title="Event 1",
            description="Desc 1",
            category="Music",
            venue="Venue 1",
            event_datetime=future,
            ticket_price=Decimal("500.00"),
            total_seats=50,
        ),
        actor_id=1,
        actor_role="admin",
    )
    e2 = service.create_event(
        payload=EventCreate(
            event_code="EVT-002",
            title="Event 2",
            description="Desc 2",
            category="Tech",
            venue="Venue 2",
            event_datetime=future,
            ticket_price=Decimal("800.00"),
            total_seats=50,
        ),
        actor_id=1,
        actor_role="admin",
    )

    # Duplicate on create (case-insensitive)
    with pytest.raises(ConflictError, match="event_code"):
        service.create_event(
            payload=EventCreate(
                event_code="evt-001",
                title="Another",
                description="Desc",
                category="Music",
                venue="Venue",
                event_datetime=future,
                ticket_price=Decimal("500.00"),
                total_seats=50,
            ),
            actor_id=1,
            actor_role="admin",
        )

    # Duplicate on update
    with pytest.raises(ConflictError, match="event_code"):
        service.update_event(
            event_id=e2.id,
            payload=EventUpdate(event_code="EVT-001"),
            actor_role="admin",
        )

    # Updating same event with its own event_code succeeds
    updated = service.update_event(
        event_id=e1.id,
        payload=EventUpdate(event_code="EVT-001", title="Event 1 Updated"),
        actor_role="admin",
    )
    assert updated.title == "Event 1 Updated"


def test_update_total_seats_adjusts_available_and_blocks_below_booked():
    service, repo, clock = _build_service()
    future = clock.now_utc() + timedelta(days=5)
    ev = service.create_event(
        payload=EventCreate(
            event_code="EVT-SEATS",
            title="Comedy Show",
            description="Standup",
            category="Comedy",
            venue="Auditorium",
            event_datetime=future,
            ticket_price=Decimal("499.00"),
            total_seats=50,
        ),
        actor_id=1,
        actor_role="admin",
    )
    # Simulate 20 booked seats
    repo.events[0].seats_available = 30

    with pytest.raises(ValidationError, match="booked"):
        service.update_event(
            event_id=ev.id,
            payload=EventUpdate(total_seats=15),
            actor_role="admin",
        )

    updated = service.update_event(
        event_id=ev.id,
        payload=EventUpdate(total_seats=80),
        actor_role="admin",
    )
    assert updated.total_seats == 80
    assert updated.seats_available == 60


def test_delete_missing_event_raises_not_found():
    service, _, _ = _build_service()
    with pytest.raises(NotFoundError):
        service.delete_event(event_id=999, actor_role="admin")


def test_composable_event_search_filters():
    service, repo, clock = _build_service()
    t1 = clock.now_utc() + timedelta(days=2)
    t2 = clock.now_utc() + timedelta(days=10)
    t3 = clock.now_utc() + timedelta(days=20)

    service.create_event(
        payload=EventCreate(
            event_code="M-1",
            title="Indie Rock Festival",
            description="Live bands",
            category="Music",
            venue="Mumbai Arena",
            event_datetime=t1,
            ticket_price=Decimal("1200.00"),
            total_seats=100,
        ),
        actor_id=1,
        actor_role="admin",
    )
    e2 = service.create_event(
        payload=EventCreate(
            event_code="T-1",
            title="PyCon India",
            description="Python & AI conference",
            category="Tech",
            venue="Bengaluru Convention",
            event_datetime=t2,
            ticket_price=Decimal("2500.00"),
            total_seats=50,
        ),
        actor_id=1,
        actor_role="admin",
    )
    service.create_event(
        payload=EventCreate(
            event_code="M-2",
            title="Jazz Night",
            description="Smooth jazz",
            category="Music",
            venue="Mumbai Club",
            event_datetime=t3,
            ticket_price=Decimal("800.00"),
            total_seats=10,
        ),
        actor_id=1,
        actor_role="admin",
    )
    # Mark e2 sold out
    repo.get_by_id(e2.id).seats_available = 0

    filters = build_event_filters(
        EventSearchParams(
            query="mumbai",
            category="Music",
            max_price=Decimal("1000.00"),
            only_available=True,
        )
    )
    assert any(isinstance(f, KeywordFilter) for f in filters)
    assert any(isinstance(f, CategoryFilter) for f in filters)
    assert any(isinstance(f, MaxPriceFilter) for f in filters)
    assert any(isinstance(f, OnlyAvailableFilter) for f in filters)

    results = service.search_events(
        EventSearchParams(
            query="mumbai",
            category="Music",
            max_price=Decimal("1000.00"),
            only_available=True,
        )
    )
    assert len(results) == 1
    assert results[0].event_code == "M-2"

    # Date range filters
    date_filters = build_event_filters(
        EventSearchParams(
            date_from=t1 + timedelta(days=1),
            date_to=t2 + timedelta(days=1),
        )
    )
    assert any(isinstance(f, DateFromFilter) for f in date_filters)
    assert any(isinstance(f, DateToFilter) for f in date_filters)
    date_results = service.search_events(
        EventSearchParams(
            date_from=t1 + timedelta(days=1),
            date_to=t2 + timedelta(days=1),
        )
    )
    assert [r.event_code for r in date_results] == ["T-1"]
