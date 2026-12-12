"""SQLAlchemy repository for hashed OTP tokens."""

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.otp import OtpToken


class SqlAlchemyOtpRepository:
    """PostgreSQL-backed OTP token repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def invalidate_active(self, *, email: str, purpose: str, used_at: datetime) -> None:
        stmt = (
            update(OtpToken)
            .where(
                OtpToken.email == email.strip().lower(),
                OtpToken.purpose == purpose,
                OtpToken.used_at.is_(None),
            )
            .values(used_at=used_at)
        )
        self._session.execute(stmt)
        self._session.flush()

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
    ) -> OtpToken:
        token = OtpToken(
            user_id=user_id,
            email=email.strip().lower(),
            otp_hash=otp_hash,
            purpose=purpose,
            expires_at=expires_at,
            used_at=None,
            attempts=0,
            max_attempts=max_attempts,
            created_at=created_at,
        )
        self._session.add(token)
        self._session.flush()
        self._session.refresh(token)
        return token

    def get_latest_active(self, *, email: str, purpose: str) -> OtpToken | None:
        stmt = (
            select(OtpToken)
            .where(
                OtpToken.email == email.strip().lower(),
                OtpToken.purpose == purpose,
                OtpToken.used_at.is_(None),
            )
            .order_by(OtpToken.created_at.desc(), OtpToken.id.desc())
        )
        return self._session.scalars(stmt).first()

    def save(self, token: OtpToken) -> OtpToken:
        self._session.add(token)
        self._session.flush()
        self._session.refresh(token)
        return token
