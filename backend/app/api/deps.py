"""FastAPI dependency injection wiring (DIP)."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.email import ConsoleEmailSender, EmailSender, SmtpGmailSender
from app.core.security import decode_access_token
from app.repositories.booking_repo import SqlAlchemyBookingRepository
from app.repositories.event_repo import SqlAlchemyEventRepository
from app.repositories.otp_repo import SqlAlchemyOtpRepository
from app.repositories.protocols import (
    BookingRepositoryProtocol,
    EventRepositoryProtocol,
    OtpRepositoryProtocol,
    UserRepositoryProtocol,
)
from app.repositories.user_repo import SqlAlchemyUserRepository
from app.schemas.auth import UserResponse
from app.services.auth_service import AuthService
from app.services.booking_service import BookingService
from app.services.event_service import EventService
from app.services.exceptions import ForbiddenError, UnauthorizedError
from app.services.otp_service import OtpService

_bearer_scheme = HTTPBearer(auto_error=False)


def get_clock() -> Clock:
    """Provide the UTC Clock implementation."""
    return SystemClock()


def get_email_sender(
    settings: Annotated[Settings, Depends(get_settings)],
) -> EmailSender:
    """Provide the configured EmailSender strategy (Gmail SMTP or Console)."""
    if settings.email_backend.lower() == "smtp":
        return SmtpGmailSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user,
            password=settings.smtp_password,
            from_email=settings.email_from,
        )
    return ConsoleEmailSender()


def get_user_repo(db: Annotated[Session, Depends(get_db)]) -> UserRepositoryProtocol:
    return SqlAlchemyUserRepository(db)


def get_otp_repo(db: Annotated[Session, Depends(get_db)]) -> OtpRepositoryProtocol:
    return SqlAlchemyOtpRepository(db)


def get_event_repo(db: Annotated[Session, Depends(get_db)]) -> EventRepositoryProtocol:
    return SqlAlchemyEventRepository(db)


def get_booking_repo(db: Annotated[Session, Depends(get_db)]) -> BookingRepositoryProtocol:
    return SqlAlchemyBookingRepository(db)


def get_otp_service(
    otp_repo: Annotated[OtpRepositoryProtocol, Depends(get_otp_repo)],
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
    clock: Annotated[Clock, Depends(get_clock)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> OtpService:
    return OtpService(
        otp_repo=otp_repo,
        email_sender=email_sender,
        clock=clock,
        expire_minutes=settings.otp_expire_minutes,
        max_attempts=settings.otp_max_attempts,
    )


def get_auth_service(
    user_repo: Annotated[UserRepositoryProtocol, Depends(get_user_repo)],
    otp_service: Annotated[OtpService, Depends(get_otp_service)],
    clock: Annotated[Clock, Depends(get_clock)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    return AuthService(
        user_repo=user_repo,
        otp_service=otp_service,
        clock=clock,
        jwt_secret_key=settings.jwt_secret_key,
        jwt_algorithm=settings.jwt_algorithm,
        jwt_expire_minutes=settings.jwt_expire_minutes,
    )


def get_event_service(
    event_repo: Annotated[EventRepositoryProtocol, Depends(get_event_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> EventService:
    return EventService(event_repo=event_repo, clock=clock)


def get_booking_service(
    booking_repo: Annotated[BookingRepositoryProtocol, Depends(get_booking_repo)],
    event_repo: Annotated[EventRepositoryProtocol, Depends(get_event_repo)],
    user_repo: Annotated[UserRepositoryProtocol, Depends(get_user_repo)],
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> BookingService:
    return BookingService(
        booking_repo=booking_repo,
        event_repo=event_repo,
        user_repo=user_repo,
        email_sender=email_sender,
        clock=clock,
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    user_repo: Annotated[UserRepositoryProtocol, Depends(get_user_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserResponse:
    """Resolve and validate the authenticated, verified user from a Bearer JWT."""
    if credentials is None:
        raise UnauthorizedError("Authentication credentials were not provided")

    try:
        payload = decode_access_token(
            token=credentials.credentials,
            secret_key=settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            now=clock.now_utc(),
        )
        user_id = int(payload["sub"])
    except (ValueError, KeyError, TypeError) as exc:
        raise UnauthorizedError("Invalid or expired authentication token") from exc

    user = user_repo.get_by_id(user_id)
    if user is None:
        raise UnauthorizedError("Authenticated user no longer exists")
    if not user.is_verified:
        raise ForbiddenError("Email is not verified")

    return UserResponse.model_validate(user)
