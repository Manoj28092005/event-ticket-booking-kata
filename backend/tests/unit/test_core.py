"""Unit tests for core security, clock, and email abstractions (Slice 1)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.clock import Clock, FakeClock, SystemClock
from app.core.email import EmailMessage, EmailSender, InMemoryEmailSender
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_otp_code,
    hash_otp,
    hash_password,
    verify_otp_hash,
    verify_password,
)


def test_system_clock_returns_timezone_aware_utc():
    clock: Clock = SystemClock()
    now = clock.now_utc()
    assert isinstance(now, datetime)
    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_fake_clock_returns_fixed_time_and_advances():
    start = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
    clock = FakeClock(start)
    assert clock.now_utc() == start

    clock.advance(minutes=10, seconds=30)
    assert clock.now_utc() == datetime(2026, 6, 1, 12, 10, 30, tzinfo=timezone.utc)


def test_password_hashing_and_verification():
    raw = "StrongPass123!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_generate_otp_code_is_6_digits_numeric():
    codes = {generate_otp_code() for _ in range(25)}
    for code in codes:
        assert len(code) == 6
        assert code.isdigit()
    assert len(codes) > 1


def test_otp_hashing_never_stores_plaintext_and_verifies_constant_time():
    otp = "048291"
    hashed = hash_otp(otp)
    assert hashed != otp
    assert otp not in hashed
    assert len(hashed) == 64  # SHA-256 hex digest
    assert verify_otp_hash(otp, hashed) is True
    assert verify_otp_hash("048292", hashed) is False


def test_jwt_create_and_decode_roundtrip():
    now = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
    token = create_access_token(
        subject="42",
        role="admin",
        secret_key="test-secret-key-at-least-32-characters-long",
        algorithm="HS256",
        expires_delta=timedelta(minutes=30),
        now=now,
    )
    payload = decode_access_token(
        token=token,
        secret_key="test-secret-key-at-least-32-characters-long",
        algorithms=["HS256"],
        now=now,
    )
    assert payload["sub"] == "42"
    assert payload["role"] == "admin"


def test_jwt_expired_token_raises_value_error():
    past = datetime(2020, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    token = create_access_token(
        subject="42",
        role="user",
        secret_key="test-secret-key-at-least-32-characters-long",
        algorithm="HS256",
        expires_delta=timedelta(minutes=5),
        now=past,
    )
    with pytest.raises(ValueError, match="expired|invalid"):
        decode_access_token(
            token=token,
            secret_key="test-secret-key-at-least-32-characters-long",
            algorithms=["HS256"],
        )


def test_in_memory_email_sender_records_messages():
    sender: EmailSender = InMemoryEmailSender()
    msg = EmailMessage(
        to_email="alice@example.com",
        subject="Verify your email",
        body="Your OTP is 123456",
    )
    sender.send(msg)
    assert len(sender.sent_messages) == 1
    assert sender.sent_messages[0].to_email == "alice@example.com"
    assert "123456" in sender.sent_messages[0].body
