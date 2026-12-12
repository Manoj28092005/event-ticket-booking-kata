"""Unit tests for AuthService and auth Pydantic schemas (Slice 3)."""

from dataclasses import dataclass
from datetime import datetime, timezone

import pytest

from app.core.clock import FakeClock
from app.core.email import InMemoryEmailSender
from app.schemas.auth import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
    UserLogin,
    UserRegister,
    VerifyOtpRequest,
)
from app.services.auth_service import AuthService
from app.services.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)
from app.services.otp_service import OtpService
from tests.unit.test_otp_service import InMemoryOtpRepository, _extract_otp_from_email


@dataclass
class FakeUser:
    id: int
    name: str
    email: str
    password_hash: str
    role: str
    is_verified: bool
    created_at: datetime


class InMemoryUserRepository:
    def __init__(self) -> None:
        self.users: list[FakeUser] = []
        self._next_id = 1

    def get_by_email(self, email: str) -> FakeUser | None:
        normalized = email.strip().lower()
        return next((u for u in self.users if u.email == normalized), None)

    def get_by_id(self, user_id: int) -> FakeUser | None:
        return next((u for u in self.users if u.id == user_id), None)

    def create(
        self,
        *,
        name: str,
        email: str,
        password_hash: str,
        role: str,
        is_verified: bool,
        created_at: datetime,
    ) -> FakeUser:
        user = FakeUser(
            id=self._next_id,
            name=name,
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
            is_verified=is_verified,
            created_at=created_at,
        )
        self._next_id += 1
        self.users.append(user)
        return user

    def save(self, user: FakeUser) -> FakeUser:
        return user


def _build_auth_service():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    user_repo = InMemoryUserRepository()
    otp_repo = InMemoryOtpRepository()
    email_sender = InMemoryEmailSender()
    otp_service = OtpService(
        otp_repo=otp_repo,
        email_sender=email_sender,
        clock=clock,
        expire_minutes=10,
        max_attempts=5,
    )
    auth_service = AuthService(
        user_repo=user_repo,
        otp_service=otp_service,
        clock=clock,
        jwt_secret_key="test-secret-key-at-least-32-characters-long",
        jwt_algorithm="HS256",
        jwt_expire_minutes=60,
    )
    return auth_service, user_repo, email_sender, clock


def test_register_creates_unverified_user_and_sends_verification_otp():
    auth, user_repo, email_sender, _ = _build_auth_service()

    result = auth.register(
        UserRegister(
            name="Alice",
            email="Alice@Example.com",
            password="Password123!",
        )
    )

    assert result.email == "alice@example.com"
    assert result.is_verified is False
    assert result.role == "user"
    assert len(user_repo.users) == 1
    assert user_repo.users[0].password_hash != "Password123!"
    assert len(email_sender.sent_messages) == 1
    assert email_sender.sent_messages[0].to_email == "alice@example.com"


def test_register_duplicate_email_raises_conflict():
    auth, _, _, _ = _build_auth_service()
    payload = UserRegister(name="Alice", email="alice@example.com", password="Password123!")
    auth.register(payload)

    with pytest.raises(ConflictError, match="already registered"):
        auth.register(payload)


def test_unverified_user_cannot_login_returns_forbidden():
    auth, _, _, _ = _build_auth_service()
    auth.register(UserRegister(name="Alice", email="alice@example.com", password="Password123!"))

    with pytest.raises(ForbiddenError, match="verify"):
        auth.login(UserLogin(email="alice@example.com", password="Password123!"))


def test_verify_email_activates_user_and_allows_login():
    auth, _, email_sender, _ = _build_auth_service()
    auth.register(UserRegister(name="Alice", email="alice@example.com", password="Password123!"))
    otp = _extract_otp_from_email(email_sender.sent_messages[0].body)

    verified_user = auth.verify_email(VerifyOtpRequest(email="alice@example.com", otp=otp))
    assert verified_user.is_verified is True

    token_resp = auth.login(UserLogin(email="alice@example.com", password="Password123!"))
    assert token_resp.access_token
    assert token_resp.token_type == "bearer"
    assert token_resp.user.email == "alice@example.com"


def test_login_wrong_password_raises_unauthorized():
    auth, _, email_sender, _ = _build_auth_service()
    auth.register(UserRegister(name="Alice", email="alice@example.com", password="Password123!"))
    otp = _extract_otp_from_email(email_sender.sent_messages[0].body)
    auth.verify_email(VerifyOtpRequest(email="alice@example.com", otp=otp))

    with pytest.raises(UnauthorizedError, match="Invalid"):
        auth.login(UserLogin(email="alice@example.com", password="WrongPassword!"))


def test_resend_otp_issues_new_code_for_unverified_user():
    auth, _, email_sender, clock = _build_auth_service()
    auth.register(UserRegister(name="Alice", email="alice@example.com", password="Password123!"))
    clock.advance(minutes=1)

    auth.resend_verification_otp(email="alice@example.com")
    assert len(email_sender.sent_messages) == 2

    latest_otp = _extract_otp_from_email(email_sender.sent_messages[1].body)
    verified = auth.verify_email(VerifyOtpRequest(email="alice@example.com", otp=latest_otp))
    assert verified.is_verified is True


def test_resend_otp_for_already_verified_user_raises_validation_error():
    auth, _, email_sender, _ = _build_auth_service()
    auth.register(UserRegister(name="Alice", email="alice@example.com", password="Password123!"))
    otp = _extract_otp_from_email(email_sender.sent_messages[0].body)
    auth.verify_email(VerifyOtpRequest(email="alice@example.com", otp=otp))

    with pytest.raises(ValidationError, match="already verified"):
        auth.resend_verification_otp(email="alice@example.com")


def test_resend_otp_for_unknown_user_raises_not_found():
    auth, _, _, _ = _build_auth_service()
    with pytest.raises(NotFoundError):
        auth.resend_verification_otp(email="nobody@example.com")


def test_forgot_and_reset_password_updates_hash_and_invalidates_otp():
    auth, _, email_sender, _ = _build_auth_service()
    auth.register(UserRegister(name="Alice", email="alice@example.com", password="OldPassword123!"))
    verify_otp = _extract_otp_from_email(email_sender.sent_messages[0].body)
    auth.verify_email(VerifyOtpRequest(email="alice@example.com", otp=verify_otp))

    auth.forgot_password(ForgotPasswordRequest(email="alice@example.com"))
    assert len(email_sender.sent_messages) == 2
    reset_otp = _extract_otp_from_email(email_sender.sent_messages[1].body)

    # Verify verification OTP cannot be used for reset, and reset OTP works once
    auth.reset_password(
        ResetPasswordRequest(
            email="alice@example.com",
            otp=reset_otp,
            new_password="NewPassword456!",
        )
    )

    with pytest.raises(UnauthorizedError):
        auth.login(UserLogin(email="alice@example.com", password="OldPassword123!"))

    token_resp = auth.login(UserLogin(email="alice@example.com", password="NewPassword456!"))
    assert token_resp.access_token

    # Reusing the same reset OTP fails
    with pytest.raises(ValidationError):
        auth.reset_password(
            ResetPasswordRequest(
                email="alice@example.com",
                otp=reset_otp,
                new_password="AnotherPassword789!",
            )
        )
