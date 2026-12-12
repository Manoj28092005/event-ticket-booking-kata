"""Clock abstraction for deterministic time handling in domain services and tests."""

from datetime import datetime, timedelta, timezone
from typing import Protocol


class Clock(Protocol):
    """Protocol providing the current UTC timestamp."""

    def now_utc(self) -> datetime:
        """Return a timezone-aware UTC datetime."""
        ...


class SystemClock:
    """Production clock backed by the system UTC wall clock."""

    def now_utc(self) -> datetime:
        return datetime.now(timezone.utc)


class FakeClock:
    """Deterministic clock for unit and integration tests."""

    def __init__(self, initial: datetime | None = None) -> None:
        if initial is None:
            self._now = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        else:
            if initial.tzinfo is None:
                raise ValueError("FakeClock requires a timezone-aware datetime")
            self._now = initial.astimezone(timezone.utc)

    def now_utc(self) -> datetime:
        return self._now

    def advance(self, **kwargs: float) -> datetime:
        """Advance the fake clock by a timedelta constructed from kwargs."""
        self._now = self._now + timedelta(**kwargs)
        return self._now

    def set_now(self, new_time: datetime) -> None:
        if new_time.tzinfo is None:
            raise ValueError("FakeClock requires a timezone-aware datetime")
        self._now = new_time.astimezone(timezone.utc)
