"""Unit tests for OtpService security invariants (Slice 2)."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest

from app.core.clock import FakeClock
from app.core.email import InMemoryEmailSender
from app.services.exceptions import ValidationError
from app.services.otp_service import OtpPurpose, OtpService


@dataclass
class FakeOtpToken:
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


class InMemoryOtpRepository:
    def __init__(self) -> None:
        self.tokens: list[FakeOtpToken] = []
        self._next_id = 1

    def invalidate_active(self, *, email: str, purpose: str, used_at: datetime) -> None:
        for tok in self.tokens:
            if tok.email == email and tok.purpose == purpose and tok.used_at is None:
                tok.used_at = used_at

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
    ) -> FakeOtpToken:
        tok = FakeOtpToken(
            id=self._next_id,
            user_id=user_id,
            email=email,
            otp_hash=otp_hash,
            purpose=purpose,
            expires_at=expires_at,
            used_at=None,
            attempts=0,
            max_attempts=max_attempts,
            created_at=created_at,
        )
        self._next_id += 1
        self.tokens.append(tok)
        return tok

    def get_latest_active(self, *, email: str, purpose: str) -> FakeOtpToken | None:
        active = [
            tok
            for tok in self.tokens
            if tok.email == email and tok.purpose == purpose and tok.used_at is None
        ]
        if not active:
            return None
        return max(active, key=lambda t: (t.created_at, t.id))

    def save(self, token: FakeOtpToken) -> FakeOtpToken:
        return token


def _extract_otp_from_email(body: str) -> str:
    for word in body.replace(".", " ").split():
        if len(word) == 6 and word.isdigit():
            return word
    raise AssertionError(f"No 6-digit OTP found in email body: {body}")


def test_issue_otp_stores_only_hash_and_sends_email():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    repo = InMemoryOtpRepository()
    email_sender = InMemoryEmailSender()
    service = OtpService(
        otp_repo=repo,
        email_sender=email_sender,
        clock=clock,
        expire_minutes=10,
        max_attempts=5,
    )

    service.issue_otp(
        user_id=1,
        email="alice@example.com",
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )

    assert len(email_sender.sent_messages) == 1
    sent_code = _extract_otp_from_email(email_sender.sent_messages[0].body)
    assert len(repo.tokens) == 1
    stored = repo.tokens[0]
    assert stored.otp_hash != sent_code
    assert sent_code not in stored.otp_hash
    assert stored.expires_at == clock.now_utc() + timedelta(minutes=10)
    assert stored.used_at is None


def test_verify_otp_succeeds_once_and_blocks_reuse():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    repo = InMemoryOtpRepository()
    email_sender = InMemoryEmailSender()
    service = OtpService(otp_repo=repo, email_sender=email_sender, clock=clock)

    service.issue_otp(
        user_id=1,
        email="alice@example.com",
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )
    code = _extract_otp_from_email(email_sender.sent_messages[0].body)

    service.verify_and_consume(
        email="alice@example.com",
        otp_code=code,
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )
    assert repo.tokens[0].used_at == clock.now_utc()

    with pytest.raises(ValidationError, match="Invalid or expired OTP"):
        service.verify_and_consume(
            email="alice@example.com",
            otp_code=code,
            purpose=OtpPurpose.EMAIL_VERIFICATION,
        )


def test_otp_enforces_purpose_separation():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    repo = InMemoryOtpRepository()
    email_sender = InMemoryEmailSender()
    service = OtpService(otp_repo=repo, email_sender=email_sender, clock=clock)

    service.issue_otp(
        user_id=1,
        email="alice@example.com",
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )
    code = _extract_otp_from_email(email_sender.sent_messages[0].body)

    with pytest.raises(ValidationError, match="Invalid or expired OTP"):
        service.verify_and_consume(
            email="alice@example.com",
            otp_code=code,
            purpose=OtpPurpose.PASSWORD_RESET,
        )


def test_otp_expires_after_10_minutes():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    repo = InMemoryOtpRepository()
    email_sender = InMemoryEmailSender()
    service = OtpService(
        otp_repo=repo,
        email_sender=email_sender,
        clock=clock,
        expire_minutes=10,
    )

    service.issue_otp(
        user_id=1,
        email="alice@example.com",
        purpose=OtpPurpose.PASSWORD_RESET,
    )
    code = _extract_otp_from_email(email_sender.sent_messages[0].body)

    clock.advance(minutes=10, seconds=1)

    with pytest.raises(ValidationError, match="expired"):
        service.verify_and_consume(
            email="alice@example.com",
            otp_code=code,
            purpose=OtpPurpose.PASSWORD_RESET,
        )


def test_otp_invalidated_after_max_failed_attempts():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    repo = InMemoryOtpRepository()
    email_sender = InMemoryEmailSender()
    service = OtpService(
        otp_repo=repo,
        email_sender=email_sender,
        clock=clock,
        max_attempts=5,
    )

    service.issue_otp(
        user_id=1,
        email="alice@example.com",
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )
    real_code = _extract_otp_from_email(email_sender.sent_messages[0].body)
    wrong_code = "000000" if real_code != "000000" else "999999"

    for _ in range(5):
        with pytest.raises(ValidationError):
            service.verify_and_consume(
                email="alice@example.com",
                otp_code=wrong_code,
                purpose=OtpPurpose.EMAIL_VERIFICATION,
            )

    # 6th attempt even with real code must fail because max attempts invalidated the OTP
    with pytest.raises(ValidationError, match="Invalid|attempts|expired"):
        service.verify_and_consume(
            email="alice@example.com",
            otp_code=real_code,
            purpose=OtpPurpose.EMAIL_VERIFICATION,
        )


def test_issuing_new_otp_invalidates_previous_active_otp():
    clock = FakeClock(datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc))
    repo = InMemoryOtpRepository()
    email_sender = InMemoryEmailSender()
    service = OtpService(otp_repo=repo, email_sender=email_sender, clock=clock)

    service.issue_otp(
        user_id=1,
        email="alice@example.com",
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )
    first_code = _extract_otp_from_email(email_sender.sent_messages[0].body)

    clock.advance(minutes=1)
    service.issue_otp(
        user_id=1,
        email="alice@example.com",
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )
    second_code = _extract_otp_from_email(email_sender.sent_messages[1].body)

    if first_code != second_code:
        with pytest.raises(ValidationError):
            service.verify_and_consume(
                email="alice@example.com",
                otp_code=first_code,
                purpose=OtpPurpose.EMAIL_VERIFICATION,
            )

    service.verify_and_consume(
        email="alice@example.com",
        otp_code=second_code,
        purpose=OtpPurpose.EMAIL_VERIFICATION,
    )
