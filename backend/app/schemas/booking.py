"""Segregated booking Pydantic v2 schemas."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.event import EventResponse


class BookingCreate(BaseModel):
    """Payload to book one or more tickets for an event."""

    tickets: int = Field(ge=1)


class BookingResponse(BaseModel):
    """Public booking representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    event_id: int
    tickets: int
    ticket_price_at_booking: Decimal
    total_price: Decimal
    status: Literal["confirmed", "cancelled"]
    booked_at: datetime
    cancelled_at: datetime | None = None
    event: EventResponse | None = None
