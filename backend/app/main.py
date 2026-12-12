"""FastAPI application entrypoint (exports `app = FastAPI(...)` for Vercel & Uvicorn)."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.error_handlers import register_exception_handlers
from app.api.routes import auth, bookings, events, health
from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.security import hash_password
from app.repositories.user_repo import SqlAlchemyUserRepository

logger = logging.getLogger(__name__)


def ensure_seed_admin() -> None:
    """Idempotently create the configured bootstrap admin account if missing."""
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        return

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        repo = SqlAlchemyUserRepository(db)
        if repo.get_by_email(settings.admin_email) is None:
            repo.create(
                name=settings.admin_name,
                email=settings.admin_email,
                password_hash=hash_password(settings.admin_password),
                role="admin",
                is_verified=True,
                created_at=SystemClock().now_utc(),
            )
            db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        ensure_seed_admin()
    except Exception as exc:  # pragma: no cover - safe startup if DB migrations not yet applied
        logger.warning("Skipping seed admin bootstrap on startup: %s", exc)
    yield


def create_app() -> FastAPI:
    """Application factory creating the configured FastAPI instance."""
    settings = get_settings()
    application = FastAPI(
        title="Event Ticket Booking System",
        version="1.0.0",
        lifespan=lifespan,
    )

    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(events.router)
    application.include_router(bookings.router)
    return application


app = create_app()
