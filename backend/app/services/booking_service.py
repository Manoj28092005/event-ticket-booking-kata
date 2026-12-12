"""Booking domain service enforcing atomic seat locking, pricing, notifications, and cancellation."""

from decimal import Decimal

from app.core.clock import Clock
from app.core.email import EmailMessage, EmailSender
from app.repositories.protocols import (
    BookingRepositoryProtocol,
    EventRepositoryProtocol,
    UserRepositoryProtocol,
)
from app.schemas.booking import BookingCreate, BookingResponse
from app.services.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)


class BookingService:
    """Domain service for ticket booking and cancellation with row-level locking."""

    def __init__(
        self,
        *,
        booking_repo: BookingRepositoryProtocol,
        event_repo: EventRepositoryProtocol,
        user_repo: UserRepositoryProtocol,
        email_sender: EmailSender,
        clock: Clock,
    ) -> None:
        self._booking_repo = booking_repo
        self._event_repo = event_repo
        self._user_repo = user_repo
        self._email_sender = email_sender
        self._clock = clock

    def _notify_user(self, *, user_id: int, subject: str, body: str) -> None:
        """Look up the booking user's email and dispatch a transactional notification."""
        user = self._user_repo.get_by_id(user_id)
        if user is None:
            return
        self._email_sender.send(
            EmailMessage(
                to_email=user.email,
                subject=subject,
                body=body,
            )
        )

    def book_event(
        self,
        *,
        event_id: int,
        user_id: int,
        payload: BookingCreate,
    ) -> BookingResponse:
        """Atomically lock the event row, validate rules, decrement seats, and email confirmation."""
        now = self._clock.now_utc()
        event = self._event_repo.get_by_id_for_update(event_id)
        if event is None:
            raise NotFoundError("Event not found")

        if event.event_datetime <= now:
            raise ValidationError("Cannot book tickets for a past event")

        if payload.tickets < 1 or payload.tickets > event.seats_available:
            raise ValidationError(
                f"Requested tickets ({payload.tickets}) exceed available seats ({event.seats_available})"
            )

        event.seats_available -= payload.tickets
        event.updated_at = now
        self._event_repo.save(event)

        total_price = (Decimal(event.ticket_price) * payload.tickets).quantize(Decimal("0.01"))
        booking = self._booking_repo.create(
            user_id=user_id,
            event_id=event.id,
            tickets=payload.tickets,
            ticket_price_at_booking=Decimal(event.ticket_price),
            total_price=total_price,
            status="confirmed",
            booked_at=now,
        )

        self._notify_user(
            user_id=user_id,
            subject=f"Booking Confirmed: {event.title} ({event.event_code})",
            body=(
                f"Your booking #{booking.id} is confirmed.\n"
                f"Event: {event.title} ({event.event_code})\n"
                f"Venue: {event.venue}\n"
                f"Date & Time (UTC): {event.event_datetime.isoformat()}\n"
                f"Tickets: {booking.tickets}\n"
                f"Total Paid: ₹{booking.total_price}\n"
            ),
        )
        return BookingResponse.model_validate(booking)

    def list_user_bookings(self, *, user_id: int) -> list[BookingResponse]:
        """List all bookings belonging to the given user."""
        bookings = self._booking_repo.list_by_user(user_id)
        return [BookingResponse.model_validate(b) for b in bookings]

    def cancel_booking(self, *, booking_id: int, user_id: int) -> BookingResponse:
        """Cancel a confirmed booking before event_datetime, restore seats, and email confirmation."""
        now = self._clock.now_utc()
        booking = self._booking_repo.get_by_id_for_update(booking_id)
        if booking is None:
            raise NotFoundError("Booking not found")

        if booking.user_id != user_id:
            raise ForbiddenError("Only the booking owner can cancel this booking")

        if booking.status == "cancelled":
            raise ConflictError("Booking is already cancelled")

        event = self._event_repo.get_by_id_for_update(booking.event_id)
        if event is None:
            raise NotFoundError("Event not found")

        if event.event_datetime <= now:
            raise ValidationError("Cannot cancel booking after event has started or passed")

        event.seats_available += booking.tickets
        event.updated_at = now
        self._event_repo.save(event)

        booking.status = "cancelled"
        booking.cancelled_at = now
        saved = self._booking_repo.save(booking)

        self._notify_user(
            user_id=user_id,
            subject=f"Booking Cancelled: {event.title} ({event.event_code})",
            body=(
                f"Your booking #{saved.id} has been cancelled.\n"
                f"Event: {event.title} ({event.event_code})\n"
                f"Tickets Released: {saved.tickets}\n"
                f"Booking Total: ₹{saved.total_price}\n"
                f"Cancelled At (UTC): {now.isoformat()}\n"
            ),
        )
        return BookingResponse.model_validate(saved)
