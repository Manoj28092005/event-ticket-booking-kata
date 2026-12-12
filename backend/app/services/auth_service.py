"""Authentication domain service (registration, OTP verification, login, password reset)."""

from datetime import timedelta

from app.core.clock import Clock
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.protocols import UserRepositoryProtocol
from app.schemas.auth import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyOtpRequest,
)
from app.services.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)
from app.services.otp_service import OtpPurpose, OtpService


class AuthService:
    """Orchestrates user registration, email OTP verification, login, and password resets."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryProtocol,
        otp_service: OtpService,
        clock: Clock,
        jwt_secret_key: str,
        jwt_algorithm: str = "HS256",
        jwt_expire_minutes: int = 60,
    ) -> None:
        self._user_repo = user_repo
        self._otp_service = otp_service
        self._clock = clock
        self._jwt_secret_key = jwt_secret_key
        self._jwt_algorithm = jwt_algorithm
        self._jwt_expire_minutes = jwt_expire_minutes

    def register(self, payload: UserRegister) -> UserResponse:
        """Register an unverified user and dispatch a 6-digit verification OTP."""
        normalized_email = payload.email.strip().lower()
        existing = self._user_repo.get_by_email(normalized_email)
        if existing is not None:
            raise ConflictError("Email is already registered")

        user = self._user_repo.create(
            name=payload.name.strip(),
            email=normalized_email,
            password_hash=hash_password(payload.password),
            role="user",
            is_verified=False,
            created_at=self._clock.now_utc(),
        )
        self._otp_service.issue_otp(
            user_id=user.id,
            email=user.email,
            purpose=OtpPurpose.EMAIL_VERIFICATION,
        )
        return UserResponse.model_validate(user)

    def verify_email(self, payload: VerifyOtpRequest) -> UserResponse:
        """Verify a user's email address with a valid EMAIL_VERIFICATION OTP."""
        normalized_email = payload.email.strip().lower()
        user = self._user_repo.get_by_email(normalized_email)
        if user is None:
            raise NotFoundError("User not found")

        self._otp_service.verify_and_consume(
            email=normalized_email,
            otp_code=payload.otp,
            purpose=OtpPurpose.EMAIL_VERIFICATION,
        )
        user.is_verified = True
        saved = self._user_repo.save(user)
        return UserResponse.model_validate(saved)

    def resend_verification_otp(self, *, email: str) -> None:
        """Re-issue an email verification OTP for an unverified user."""
        normalized_email = email.strip().lower()
        user = self._user_repo.get_by_email(normalized_email)
        if user is None:
            raise NotFoundError("User not found")
        if user.is_verified:
            raise ValidationError("Email is already verified")

        self._otp_service.issue_otp(
            user_id=user.id,
            email=user.email,
            purpose=OtpPurpose.EMAIL_VERIFICATION,
        )

    def login(self, payload: UserLogin) -> TokenResponse:
        """Authenticate a verified user and return a signed JWT access token."""
        normalized_email = payload.email.strip().lower()
        user = self._user_repo.get_by_email(normalized_email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")

        if not user.is_verified:
            raise ForbiddenError(
                "Email is not verified. Please verify your email using the OTP sent to you."
            )

        token = create_access_token(
            subject=str(user.id),
            role=user.role,
            secret_key=self._jwt_secret_key,
            algorithm=self._jwt_algorithm,
            expires_delta=timedelta(minutes=self._jwt_expire_minutes),
            now=self._clock.now_utc(),
        )
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            user=UserResponse.model_validate(user),
        )

    def forgot_password(self, payload: ForgotPasswordRequest) -> None:
        """Send a password-reset OTP if the account exists (no account enumeration)."""
        normalized_email = payload.email.strip().lower()
        user = self._user_repo.get_by_email(normalized_email)
        if user is None:
            return

        self._otp_service.issue_otp(
            user_id=user.id,
            email=user.email,
            purpose=OtpPurpose.PASSWORD_RESET,
        )

    def reset_password(self, payload: ResetPasswordRequest) -> None:
        """Validate reset OTP, update password hash, and consume OTP."""
        normalized_email = payload.email.strip().lower()
        user = self._user_repo.get_by_email(normalized_email)
        if user is None:
            raise ValidationError("Invalid or expired OTP")

        self._otp_service.verify_and_consume(
            email=normalized_email,
            otp_code=payload.otp,
            purpose=OtpPurpose.PASSWORD_RESET,
        )
        user.password_hash = hash_password(payload.new_password)
        self._user_repo.save(user)
