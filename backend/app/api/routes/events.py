"""Event browsing, search, and admin management routes."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_user, get_event_service
from app.schemas.auth import UserResponse
from app.schemas.event import EventCreate, EventResponse, EventSearchParams, EventUpdate
from app.services.event_service import EventService

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("", response_model=list[EventResponse], status_code=status.HTTP_200_OK)
def list_events(
    event_service: Annotated[EventService, Depends(get_event_service)],
) -> list[EventResponse]:
    return event_service.list_events()


@router.get("/search", response_model=list[EventResponse], status_code=status.HTTP_200_OK)
def search_events(
    event_service: Annotated[EventService, Depends(get_event_service)],
    query: str | None = Query(default=None),
    category: str | None = Query(default=None),
    venue: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    max_price: Decimal | None = Query(default=None, ge=Decimal("0.00")),
    only_available: bool = Query(default=False),
) -> list[EventResponse]:
    params = EventSearchParams(
        query=query,
        category=category,
        venue=venue,
        date_from=date_from,
        date_to=date_to,
        max_price=max_price,
        only_available=only_available,
    )
    return event_service.search_events(params)


@router.get("/{event_id}", response_model=EventResponse, status_code=status.HTTP_200_OK)
def get_event(
    event_id: int,
    event_service: Annotated[EventService, Depends(get_event_service)],
) -> EventResponse:
    return event_service.get_event(event_id)


@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    event_service: Annotated[EventService, Depends(get_event_service)],
) -> EventResponse:
    return event_service.create_event(
        payload=payload,
        actor_id=current_user.id,
        actor_role=current_user.role,
    )


@router.put("/{event_id}", response_model=EventResponse, status_code=status.HTTP_200_OK)
def update_event(
    event_id: int,
    payload: EventUpdate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    event_service: Annotated[EventService, Depends(get_event_service)],
) -> EventResponse:
    return event_service.update_event(
        event_id=event_id,
        payload=payload,
        actor_role=current_user.role,
    )


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: int,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    event_service: Annotated[EventService, Depends(get_event_service)],
) -> Response:
    event_service.delete_event(event_id=event_id, actor_role=current_user.role)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
