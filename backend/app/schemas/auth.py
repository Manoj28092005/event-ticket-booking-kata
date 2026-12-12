"""Segregated authentication and OTP Pydantic v2 schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegister(BaseModel):
    """Payload for user registration."""

    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    """Payload for user login."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class VerifyOtpRequest(BaseModel):
    """Payload to verify registration email via 6-digit OTP."""

    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResendOtpRequest(BaseModel):
    """Payload to resend email verification OTP."""

    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    """Payload to initiate password reset OTP."""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Payload to verify reset OTP and set a new password."""

    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    """Public user representation (never exposes password hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: str
    is_verified: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token response paired with user metadata."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class MessageResponse(BaseModel):
    """Generic status message response."""

    message: str
