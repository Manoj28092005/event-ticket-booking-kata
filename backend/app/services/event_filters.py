"""Composable Open/Closed filter builders for event search."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Callable, Protocol

from sqlalchemy import or_

from app.schemas.event import EventSearchParams


class EventFilter(Protocol):
    """Strategy protocol for an individual event search filter."""

    def matches(self, event: Any) -> bool:
        """Evaluate filter in-memory (for unit tests and domain specs)."""
        ...

    def to_sqlalchemy(self, model: Any) -> Any:
        """Build a SQLAlchemy boolean clause for database queries."""
        ...


@dataclass(frozen=True)
class KeywordFilter:
    """Case-insensitive substring match across title, description, venue, and event_code."""

    keyword: str

    def matches(self, event: Any) -> bool:
        needle = self.keyword.strip().lower()
        haystack = " ".join(
            [event.title, event.description, event.venue, event.event_code]
        ).lower()
        return needle in haystack

    def to_sqlalchemy(self, model: Any) -> Any:
        pattern = f"%{self.keyword.strip()}%"
        return or_(
            model.title.ilike(pattern),
            model.description.ilike(pattern),
            model.venue.ilike(pattern),
            model.event_code.ilike(pattern),
        )


@dataclass(frozen=True)
class CategoryFilter:
    """Case-insensitive exact category match."""

    category: str

    def matches(self, event: Any) -> bool:
        return event.category.strip().lower() == self.category.strip().lower()

    def to_sqlalchemy(self, model: Any) -> Any:
        return model.category.ilike(self.category.strip())


@dataclass(frozen=True)
class VenueFilter:
    """Case-insensitive venue substring match."""

    venue: str

    def matches(self, event: Any) -> bool:
        return self.venue.strip().lower() in event.venue.lower()

    def to_sqlalchemy(self, model: Any) -> Any:
        return model.venue.ilike(f"%{self.venue.strip()}%")


@dataclass(frozen=True)
class DateFromFilter:
    """Lower bound on event_datetime (inclusive)."""

    date_from: datetime

    def matches(self, event: Any) -> bool:
        return event.event_datetime >= self.date_from

    def to_sqlalchemy(self, model: Any) -> Any:
        return model.event_datetime >= self.date_from


@dataclass(frozen=True)
class DateToFilter:
    """Upper bound on event_datetime (inclusive)."""

    date_to: datetime

    def matches(self, event: Any) -> bool:
        return event.event_datetime <= self.date_to

    def to_sqlalchemy(self, model: Any) -> Any:
        return model.event_datetime <= self.date_to


@dataclass(frozen=True)
class MaxPriceFilter:
    """Upper bound on ticket_price (inclusive)."""

    max_price: Decimal

    def matches(self, event: Any) -> bool:
        return event.ticket_price <= self.max_price

    def to_sqlalchemy(self, model: Any) -> Any:
        return model.ticket_price <= self.max_price


@dataclass(frozen=True)
class OnlyAvailableFilter:
    """Matches events with at least one seat remaining."""

    def matches(self, event: Any) -> bool:
        return event.seats_available > 0

    def to_sqlalchemy(self, model: Any) -> Any:
        return model.seats_available > 0


FilterBuilderFn = Callable[[EventSearchParams], EventFilter | None]

_FILTER_BUILDERS: tuple[FilterBuilderFn, ...] = (
    lambda p: KeywordFilter(p.query) if p.query and p.query.strip() else None,
    lambda p: CategoryFilter(p.category) if p.category and p.category.strip() else None,
    lambda p: VenueFilter(p.venue) if p.venue and p.venue.strip() else None,
    lambda p: DateFromFilter(p.date_from) if p.date_from is not None else None,
    lambda p: DateToFilter(p.date_to) if p.date_to is not None else None,
    lambda p: MaxPriceFilter(p.max_price) if p.max_price is not None else None,
    lambda p: OnlyAvailableFilter() if p.only_available else None,
)


def build_event_filters(params: EventSearchParams) -> list[EventFilter]:
    """Compose active EventFilter instances from search parameters."""
    built = [builder(params) for builder in _FILTER_BUILDERS]
    return [flt for flt in built if flt is not None]
