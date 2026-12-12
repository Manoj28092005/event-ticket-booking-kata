"""End-to-end FastAPI integration tests against PostgreSQL (Slice 7)."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_clock, get_email_sender
from app.core.clock import FakeClock
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.email import InMemoryEmailSender
from app.core.security import hash_password
from app.main import app
from app.repositories.user_repo import SqlAlchemyUserRepository
from tests.unit.test_otp_service import _extract_otp_from_email


@pytest.fixture(scope="module")
def pg_engine():
    settings = get_settings()
    engine = create_engine(settings.test_database_url, pool_pre_ping=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def api_ctx(pg_engine):
    SessionLocal = sessionmaker(bind=pg_engine, autocommit=False, autoflush=False)
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    email_sender = InMemoryEmailSender()

    with SessionLocal() as cleanup_db:
        cleanup_db.execute(
            text("TRUNCATE TABLE bookings, otp_tokens, events, users RESTART IDENTITY CASCADE")
        )
        # Seed verified admin user
        SqlAlchemyUserRepository(cleanup_db).create(
            name="Admin User",
            email="admin@eventkata.local",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            is_verified=True,
            created_at=clock.now_utc(),
        )
        cleanup_db.commit()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_clock] = lambda: clock
    app.dependency_overrides[get_email_sender] = lambda: email_sender

    with TestClient(app) as client:
        yield client, clock, email_sender

    app.dependency_overrides.clear()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint(api_ctx):
    client, _, _ = api_ctx
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_auth_register_verify_login_resend_and_password_reset_flow(api_ctx):
    client, clock, email_sender = api_ctx

    # 1. Register
    reg = client.post(
        "/api/auth/register",
        json={"name": "Rohan", "email": "rohan@example.com", "password": "Password123!"},
    )
    assert reg.status_code == 201
    assert reg.json()["is_verified"] is False
    assert len(email_sender.sent_messages) == 1

    # 2. Unverified user login -> 403 Forbidden
    blocked = client.post(
        "/api/auth/login",
        json={"email": "rohan@example.com", "password": "Password123!"},
    )
    assert blocked.status_code == 403
    assert "verify" in blocked.json()["detail"].lower()

    # 3. Resend OTP -> new code works
    clock.advance(minutes=1)
    resend = client.post("/api/auth/resend-otp", json={"email": "rohan@example.com"})
    assert resend.status_code == 200
    assert len(email_sender.sent_messages) == 2

    otp = _extract_otp_from_email(email_sender.sent_messages[1].body)
    verify = client.post(
        "/api/auth/verify-email",
        json={"email": "rohan@example.com", "otp": otp},
    )
    assert verify.status_code == 200
    assert verify.json()["is_verified"] is True

    # 4. Login succeeds
    login = client.post(
        "/api/auth/login",
        json={"email": "rohan@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/auth/me", headers=_auth_header(token))
    assert me.status_code == 200
    assert me.json()["email"] == "rohan@example.com"

    # 5. Forgot password & reset password
    forgot = client.post("/api/auth/forgot-password", json={"email": "rohan@example.com"})
    assert forgot.status_code == 200
    reset_otp = _extract_otp_from_email(email_sender.sent_messages[2].body)

    reset = client.post(
        "/api/auth/reset-password",
        json={
            "email": "rohan@example.com",
            "otp": reset_otp,
            "new_password": "NewStrongPassword456!",
        },
    )
    assert reset.status_code == 200

    old_login = client.post(
        "/api/auth/login",
        json={"email": "rohan@example.com", "password": "Password123!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"email": "rohan@example.com", "password": "NewStrongPassword456!"},
    )
    assert new_login.status_code == 200


def test_events_crud_search_and_bookings_lifecycle(api_ctx):
    client, clock, email_sender = api_ctx

    # Admin login
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@eventkata.local", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    # Register & verify regular user
    client.post(
        "/api/auth/register",
        json={"name": "Meera", "email": "meera@example.com", "password": "UserPass123!"},
    )
    user_otp = _extract_otp_from_email(email_sender.sent_messages[-1].body)
    client.post("/api/auth/verify-email", json={"email": "meera@example.com", "otp": user_otp})
    user_login = client.post(
        "/api/auth/login",
        json={"email": "meera@example.com", "password": "UserPass123!"},
    )
    user_token = user_login.json()["access_token"]

    # Non-admin cannot create event
    forbidden_ev = client.post(
        "/api/events",
        headers=_auth_header(user_token),
        json={
            "event_code": "USER-01",
            "title": "Blocked",
            "description": "No",
            "category": "Tech",
            "venue": "Hall",
            "event_datetime": (clock.now_utc() + timedelta(days=2)).isoformat(),
            "ticket_price": "500.00",
            "total_seats": 10,
        },
    )
    assert forbidden_ev.status_code == 403

    # Admin creates future and past events
    ev1 = client.post(
        "/api/events",
        headers=_auth_header(admin_token),
        json={
            "event_code": "SUNBURN-BLR",
            "title": "Sunburn Arena Bengaluru",
            "description": "Electronic dance night",
            "category": "Music",
            "venue": "Terraform Arena",
            "event_datetime": (clock.now_utc() + timedelta(days=4)).isoformat(),
            "ticket_price": "1999.00",
            "total_seats": 50,
        },
    )
    assert ev1.status_code == 201
    event_id = ev1.json()["id"]

    # Duplicate event_code -> 409 Conflict
    dup = client.post(
        "/api/events",
        headers=_auth_header(admin_token),
        json={
            "event_code": "sunburn-blr",
            "title": "Duplicate",
            "description": "Dup",
            "category": "Music",
            "venue": "Elsewhere",
            "event_datetime": (clock.now_utc() + timedelta(days=5)).isoformat(),
            "ticket_price": "999.00",
            "total_seats": 20,
        },
    )
    assert dup.status_code == 409

    # Search endpoint
    search = client.get("/api/events/search", params={"query": "Sunburn", "max_price": "2500"})
    assert search.status_code == 200
    assert len(search.json()) == 1
    assert search.json()[0]["event_code"] == "SUNBURN-BLR"

    # Book 3 tickets -> sends booking confirmation email
    emails_before_book = len(email_sender.sent_messages)
    booking_resp = client.post(
        f"/api/events/{event_id}/book",
        headers=_auth_header(user_token),
        json={"tickets": 3},
    )
    assert booking_resp.status_code == 201
    booking = booking_resp.json()
    assert booking["total_price"] == "5997.00"
    assert booking["status"] == "confirmed"
    assert len(email_sender.sent_messages) == emails_before_book + 1
    assert email_sender.sent_messages[-1].to_email == "meera@example.com"
    assert "confirmed" in email_sender.sent_messages[-1].subject.lower()

    # Verify seats_available decremented
    ev_after = client.get(f"/api/events/{event_id}").json()
    assert ev_after["seats_available"] == 47

    # List user bookings
    my_bookings = client.get("/api/bookings/me", headers=_auth_header(user_token))
    assert my_bookings.status_code == 200
    assert len(my_bookings.json()) == 1

    # Admin cannot cancel someone else's booking -> 403
    cancel_other = client.post(
        f"/api/bookings/{booking['id']}/cancel",
        headers=_auth_header(admin_token),
    )
    assert cancel_other.status_code == 403

    # Owner cancels booking -> restores seats & sends cancellation email
    emails_before_cancel = len(email_sender.sent_messages)
    cancel_own = client.post(
        f"/api/bookings/{booking['id']}/cancel",
        headers=_auth_header(user_token),
    )
    assert cancel_own.status_code == 200
    assert cancel_own.json()["status"] == "cancelled"
    assert len(email_sender.sent_messages) == emails_before_cancel + 1
    assert email_sender.sent_messages[-1].to_email == "meera@example.com"
    assert "cancelled" in email_sender.sent_messages[-1].subject.lower()

    ev_restored = client.get(f"/api/events/{event_id}").json()
    assert ev_restored["seats_available"] == 50

    # Cancel twice -> 409
    cancel_twice = client.post(
        f"/api/bookings/{booking['id']}/cancel",
        headers=_auth_header(user_token),
    )
    assert cancel_twice.status_code == 409

    # Booking past event -> 400
    past_ev = client.post(
        "/api/events",
        headers=_auth_header(admin_token),
        json={
            "event_code": "PAST-01",
            "title": "Past Meetup",
            "description": "Already happened",
            "category": "Tech",
            "venue": "Room 1",
            "event_datetime": (clock.now_utc() - timedelta(hours=2)).isoformat(),
            "ticket_price": "100.00",
            "total_seats": 10,
        },
    )
    assert past_ev.status_code == 201
    past_book = client.post(
        f"/api/events/{past_ev.json()['id']}/book",
        headers=_auth_header(user_token),
        json={"tickets": 1},
    )
    assert past_book.status_code == 400
