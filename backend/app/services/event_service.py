"""Event domain service enforcing admin authorization, unique event_code, and search."""

from app.core.clock import Clock
from app.repositories.protocols import EventRepositoryProtocol
from app.schemas.event import (
    EventCreate,
    EventResponse,
    EventSearchParams,
    EventUpdate,
)
from app.services.event_filters import build_event_filters
from app.services.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)


def _require_admin(actor_role: str) -> None:
    if actor_role != "admin":
        raise ForbiddenError("Only administrators can manage events")


class EventService:
    """Domain service for event management and composable event search."""

    def __init__(self, *, event_repo: EventRepositoryProtocol, clock: Clock) -> None:
        self._event_repo = event_repo
        self._clock = clock

    def create_event(
        self,
        *,
        payload: EventCreate,
        actor_id: int,
        actor_role: str,
    ) -> EventResponse:
        """Create a new event after verifying admin role and unique event_code."""
        _require_admin(actor_role)
        normalized_code = payload.event_code.strip().upper()
        if self._event_repo.get_by_code(normalized_code) is not None:
            raise ConflictError(f"event_code '{normalized_code}' already exists")

        now = self._clock.now_utc()
        created = self._event_repo.create(
            event_code=normalized_code,
            title=payload.title.strip(),
            description=payload.description.strip(),
            category=payload.category.strip(),
            venue=payload.venue.strip(),
            event_datetime=payload.event_datetime,
            ticket_price=payload.ticket_price,
            total_seats=payload.total_seats,
            seats_available=payload.total_seats,
            created_by=actor_id,
            now=now,
        )
        return EventResponse.model_validate(created)

    def get_event(self, event_id: int) -> EventResponse:
        """Retrieve a single event by ID."""
        event = self._event_repo.get_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found")
        return EventResponse.model_validate(event)

    def list_events(self) -> list[EventResponse]:
        """List all events ordered by event_datetime."""
        return self.search_events(EventSearchParams())

    def search_events(self, params: EventSearchParams) -> list[EventResponse]:
        """Search events using composable Open/Closed filter specs."""
        filters = build_event_filters(params)
        events = self._event_repo.search(filters)
        return [EventResponse.model_validate(ev) for ev in events]

    def update_event(
        self,
        *,
        event_id: int,
        payload: EventUpdate,
        actor_role: str,
    ) -> EventResponse:
        """Update an event while maintaining unique event_code and seat consistency."""
        _require_admin(actor_role)
        event = self._event_repo.get_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found")

        if payload.event_code is not None:
            normalized_code = payload.event_code.strip().upper()
            existing = self._event_repo.get_by_code(normalized_code)
            if existing is not None and existing.id != event_id:
                raise ConflictError(f"event_code '{normalized_code}' already exists")
            event.event_code = normalized_code

        if payload.total_seats is not None:
            booked_seats = event.total_seats - event.seats_available
            if payload.total_seats < booked_seats:
                raise ValidationError(
                    f"Cannot reduce total_seats below already booked seats ({booked_seats})"
                )
            event.total_seats = payload.total_seats
            event.seats_available = payload.total_seats - booked_seats

        if payload.title is not None:
            event.title = payload.title.strip()
        if payload.description is not None:
            event.description = payload.description.strip()
        if payload.category is not None:
            event.category = payload.category.strip()
        if payload.venue is not None:
            event.venue = payload.venue.strip()
        if payload.event_datetime is not None:
            event.event_datetime = payload.event_datetime
        if payload.ticket_price is not None:
            event.ticket_price = payload.ticket_price

        event.updated_at = self._clock.now_utc()
        saved = self._event_repo.save(event)
        return EventResponse.model_validate(saved)

    def delete_event(self, *, event_id: int, actor_role: str) -> None:
        """Delete an event (admin only)."""
        _require_admin(actor_role)
        event = self._event_repo.get_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found")
        self._event_repo.delete(event)
