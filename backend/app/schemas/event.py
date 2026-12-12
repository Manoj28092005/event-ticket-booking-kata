"""Segregated event Pydantic v2 schemas."""

from datetime import datetime, timezone
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class EventCreate(BaseModel):
    """Payload to create a new event (admin only)."""

    event_code: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    category: str = Field(min_length=2, max_length=80)
    venue: str = Field(min_length=2, max_length=200)
    event_datetime: datetime
    ticket_price: Decimal = Field(ge=Decimal("0.00"), decimal_places=2)
    total_seats: int = Field(ge=1, le=100000)

    @field_validator("event_datetime")
    @classmethod
    def normalize_utc(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class EventUpdate(BaseModel):
    """Payload to update an existing event (admin only)."""

    event_code: str | None = Field(default=None, min_length=2, max_length=64)
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    venue: str | None = Field(default=None, min_length=2, max_length=200)
    event_datetime: datetime | None = None
    ticket_price: Decimal | None = Field(default=None, ge=Decimal("0.00"), decimal_places=2)
    total_seats: int | None = Field(default=None, ge=1, le=100000)

    @field_validator("event_datetime")
    @classmethod
    def normalize_utc(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value) if value is not None else None


class EventResponse(BaseModel):
    """Public event representation."""

    model_config = ConfigDict(from_attributes=True)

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


class EventSearchParams(BaseModel):
    """Composable search parameters for /api/events/search."""

    query: str | None = None
    category: str | None = None
    venue: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    max_price: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    only_available: bool = False

    @field_validator("date_from", "date_to")
    @classmethod
    def normalize_dates(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value) if value is not None else None
