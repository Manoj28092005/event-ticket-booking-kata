"""Security utilities: password hashing, OTP generation/hashing, and JWT handling."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any

import bcrypt
import jwt


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def generate_otp_code(length: int = 6) -> str:
    """Generate a cryptographically random numeric OTP string."""
    upper = 10**length
    return f"{secrets.randbelow(upper):0{length}d}"


def hash_otp(otp: str) -> str:
    """Compute a SHA-256 hex digest of the OTP code (never store plaintext OTPs)."""
    return hashlib.sha256(otp.encode("utf-8")).hexdigest()


def verify_otp_hash(otp: str, otp_hash: str) -> bool:
    """Constant-time verification of a candidate OTP against its stored hash."""
    candidate_hash = hash_otp(otp)
    return hmac.compare_digest(candidate_hash, otp_hash)


def create_access_token(
    *,
    subject: str,
    role: str,
    secret_key: str,
    algorithm: str = "HS256",
    expires_delta: timedelta = timedelta(minutes=60),
    now: datetime | None = None,
) -> str:
    """Create a signed JWT access token with UTC iat and exp claims."""
    issued_at = now.astimezone(timezone.utc) if now else datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": issued_at,
        "exp": issued_at + expires_delta,
    }
    return jwt.encode(payload, secret_key, algorithm=algorithm)


def decode_access_token(
    *,
    token: str,
    secret_key: str,
    algorithms: list[str] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        if now is None:
            return jwt.decode(token, secret_key, algorithms=algorithms or ["HS256"])

        payload = jwt.decode(
            token,
            secret_key,
            algorithms=algorithms or ["HS256"],
            options={"verify_exp": False},
        )
        exp = payload.get("exp")
        if exp is None or int(now.astimezone(timezone.utc).timestamp()) >= int(exp):
            raise ValueError("Token has expired")
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise ValueError("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise ValueError("Invalid authentication token") from exc
