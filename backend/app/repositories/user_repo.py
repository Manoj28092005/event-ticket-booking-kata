"""SQLAlchemy repository for User entities."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class SqlAlchemyUserRepository:
    """PostgreSQL-backed user repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        stmt = select(User).where(User.email == normalized)
        return self._session.scalars(stmt).first()

    def get_by_id(self, user_id: int) -> User | None:
        stmt = select(User).where(User.id == user_id)
        return self._session.scalars(stmt).first()

    def create(
        self,
        *,
        name: str,
        email: str,
        password_hash: str,
        role: str,
        is_verified: bool,
        created_at: datetime,
    ) -> User:
        user = User(
            name=name,
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
            is_verified=is_verified,
            created_at=created_at,
        )
        self._session.add(user)
        self._session.flush()
        self._session.refresh(user)
        return user

    def save(self, user: User) -> User:
        self._session.add(user)
        self._session.flush()
        self._session.refresh(user)
        return user
