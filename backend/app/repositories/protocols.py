"""Repository protocols for Dependency Inversion between services and persistence."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol


class OtpRecordProtocol(Protocol):
    """Shape of an OTP token record returned by an OTP repository."""

    id: int
    user_id: int
    email: str
    otp_hash: str
    purpose: str
    expires_at: datetime
    used_at: datetime | None
    attempts: int
    max_attempts: int
    created_at: datetime


class OtpRepositoryProtocol(Protocol):
    """Persistence contract for OTP tokens."""

    def invalidate_active(self, *, email: str, purpose: str, used_at: datetime) -> None:
        """Mark all unused OTPs for (email, purpose) as invalidated."""
        ...

    def create(
        self,
        *,
        user_id: int,
        email: str,
        otp_hash: str,
        purpose: str,
        expires_at: datetime,
        max_attempts: int,
        created_at: datetime,
    ) -> Any:
        """Persist a new hashed OTP token."""
        ...

    def get_latest_active(self, *, email: str, purpose: str) -> Any | None:
        """Return the latest unused OTP token for (email, purpose), if any."""
        ...

    def save(self, token: Any) -> Any:
        """Persist mutations to an OTP token (attempts, used_at)."""
        ...


class UserRepositoryProtocol(Protocol):
    """Persistence contract for user accounts."""

    def get_by_email(self, email: str) -> Any | None:
        """Find a user by normalized email."""
        ...

    def get_by_id(self, user_id: int) -> Any | None:
        """Find a user by primary key."""
        ...

    def create(
        self,
        *,
        name: str,
        email: str,
        password_hash: str,
        role: str,
        is_verified: bool,
        created_at: datetime,
    ) -> Any:
        """Persist a new user."""
        ...

    def save(self, user: Any) -> Any:
        """Persist mutations to a user."""
        ...


class EventRepositoryProtocol(Protocol):
    """Persistence contract for events including row locking for atomic bookings."""

    def get_by_id(self, event_id: int) -> Any | None:
        """Fetch event by ID."""
        ...

    def get_by_id_for_update(self, event_id: int) -> Any | None:
        """Fetch event by ID with row-level lock (SELECT ... FOR UPDATE)."""
        ...

    def get_by_code(self, event_code: str) -> Any | None:
        """Fetch event by normalized event_code."""
        ...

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
    ) -> Any:
        """Persist a new event."""
        ...

    def save(self, event: Any) -> Any:
        """Persist changes to an event."""
        ...

    def delete(self, event: Any) -> None:
        """Delete an event."""
        ...

    def search(self, filters: list[Any]) -> list[Any]:
        """Return events matching all composed filters."""
        ...


class BookingRepositoryProtocol(Protocol):
    """Persistence contract for bookings."""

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
    ) -> Any:
        """Persist a new booking."""
        ...

    def get_by_id(self, booking_id: int) -> Any | None:
        """Fetch booking by ID."""
        ...

    def get_by_id_for_update(self, booking_id: int) -> Any | None:
        """Fetch booking by ID with row-level lock (SELECT ... FOR UPDATE)."""
        ...

    def list_by_user(self, user_id: int) -> list[Any]:
        """List all bookings owned by a user."""
        ...

    def save(self, booking: Any) -> Any:
        """Persist mutations to a booking."""
        ...
