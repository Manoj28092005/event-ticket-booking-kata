"""Authentication and OTP routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import get_auth_service, get_current_user
from app.schemas.auth import (
    ForgotPasswordRequest,
    MessageResponse,
    ResendOtpRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyOtpRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegister,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    return auth_service.register(payload)


@router.post("/verify-email", response_model=UserResponse, status_code=status.HTTP_200_OK)
def verify_email(
    payload: VerifyOtpRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    return auth_service.verify_email(payload)


@router.post("/resend-otp", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def resend_otp(
    payload: ResendOtpRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    auth_service.resend_verification_otp(email=payload.email)
    return MessageResponse(message="A fresh verification OTP has been sent to your email.")


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def login(
    payload: UserLogin,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    return auth_service.login(payload)


@router.post("/forgot-password", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def forgot_password(
    payload: ForgotPasswordRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    auth_service.forgot_password(payload)
    return MessageResponse(
        message="If an account exists for that email, a password reset OTP has been sent."
    )


@router.post("/reset-password", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def reset_password(
    payload: ResetPasswordRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    auth_service.reset_password(payload)
    return MessageResponse(message="Password has been reset successfully.")


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
def me(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    return current_user
