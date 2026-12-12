"""Ticket booking and cancellation routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import get_booking_service, get_current_user
from app.schemas.auth import UserResponse
from app.schemas.booking import BookingCreate, BookingResponse
from app.services.booking_service import BookingService

router = APIRouter(prefix="/api", tags=["bookings"])


@router.post(
    "/events/{event_id}/book",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def book_event(
    event_id: int,
    payload: BookingCreate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
) -> BookingResponse:
    return booking_service.book_event(
        event_id=event_id,
        user_id=current_user.id,
        payload=payload,
    )


@router.get("/bookings/me", response_model=list[BookingResponse], status_code=status.HTTP_200_OK)
def list_my_bookings(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
) -> list[BookingResponse]:
    return booking_service.list_user_bookings(user_id=current_user.id)


@router.post(
    "/bookings/{booking_id}/cancel",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
)
def cancel_booking(
    booking_id: int,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    booking_service: Annotated[BookingService, Depends(get_booking_service)],
) -> BookingResponse:
    return booking_service.cancel_booking(
        booking_id=booking_id,
        user_id=current_user.id,
    )
