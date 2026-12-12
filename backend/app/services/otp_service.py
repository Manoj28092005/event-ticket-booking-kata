"""OTP issuance and verification domain service."""

from datetime import timedelta
from enum import StrEnum

from app.core.clock import Clock
from app.core.email import EmailMessage, EmailSender
from app.core.security import generate_otp_code, hash_otp, verify_otp_hash
from app.repositories.protocols import OtpRepositoryProtocol
from app.services.exceptions import ValidationError


class OtpPurpose(StrEnum):
    """Supported OTP purposes enforcing strict purpose isolation."""

    EMAIL_VERIFICATION = "email_verification"
    PASSWORD_RESET = "password_reset"


_PURPOSE_EMAIL_TEMPLATES: dict[OtpPurpose, tuple[str, str]] = {
    OtpPurpose.EMAIL_VERIFICATION: (
        "Verify your email address",
        "Your email verification OTP is {code}. It expires in {minutes} minutes.",
    ),
    OtpPurpose.PASSWORD_RESET: (
        "Reset your password",
        "Your password reset OTP is {code}. It expires in {minutes} minutes.",
    ),
}


class OtpService:
    """Manages OTP generation, hashed storage, expiry, attempts, and consumption."""

    def __init__(
        self,
        *,
        otp_repo: OtpRepositoryProtocol,
        email_sender: EmailSender,
        clock: Clock,
        expire_minutes: int = 10,
        max_attempts: int = 5,
    ) -> None:
        self._otp_repo = otp_repo
        self._email_sender = email_sender
        self._clock = clock
        self._expire_minutes = expire_minutes
        self._max_attempts = max_attempts

    def issue_otp(self, *, user_id: int, email: str, purpose: OtpPurpose) -> None:
        """Invalidate prior active OTPs, store a hashed 6-digit OTP, and email the user."""
        normalized_email = email.strip().lower()
        now = self._clock.now_utc()

        self._otp_repo.invalidate_active(
            email=normalized_email,
            purpose=purpose.value,
            used_at=now,
        )

        raw_code = generate_otp_code(6)
        self._otp_repo.create(
            user_id=user_id,
            email=normalized_email,
            otp_hash=hash_otp(raw_code),
            purpose=purpose.value,
            expires_at=now + timedelta(minutes=self._expire_minutes),
            max_attempts=self._max_attempts,
            created_at=now,
        )

        subject, body_template = _PURPOSE_EMAIL_TEMPLATES[purpose]
        self._email_sender.send(
            EmailMessage(
                to_email=normalized_email,
                subject=subject,
                body=body_template.format(code=raw_code, minutes=self._expire_minutes),
            )
        )

    def verify_and_consume(self, *, email: str, otp_code: str, purpose: OtpPurpose) -> None:
        """Validate an OTP against hash, expiry, purpose, and max attempts, then consume it."""
        normalized_email = email.strip().lower()
        now = self._clock.now_utc()
        token = self._otp_repo.get_latest_active(
            email=normalized_email,
            purpose=purpose.value,
        )

        if token is None:
            raise ValidationError("Invalid or expired OTP")

        if token.expires_at <= now:
            token.used_at = now
            self._otp_repo.save(token)
            raise ValidationError("OTP has expired")

        if token.attempts >= token.max_attempts:
            token.used_at = now
            self._otp_repo.save(token)
            raise ValidationError("Maximum OTP verification attempts exceeded")

        if not verify_otp_hash(otp_code.strip(), token.otp_hash):
            token.attempts += 1
            if token.attempts >= token.max_attempts:
                token.used_at = now
            self._otp_repo.save(token)
            raise ValidationError("Invalid or expired OTP")

        token.used_at = now
        self._otp_repo.save(token)
