"""
FastAPI Sub-Router for Email OTP Verification, Password Reset & Delivery Audit Logs.
Included inside identity.router under /api/v1/auth.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import get_current_user
from app.modules.identity import iam_security_service as iam_sec
from app.modules.identity import otp_service
from app.modules.identity.models import User
from app.modules.identity.schemas import (
    EmailDeliveryLogDTO,
    EmailVerificationConfirmDTO,
    EmailVerificationSendResponseDTO,
    PasswordResetConfirmDTO,
    PasswordResetConfirmResponseDTO,
    PasswordResetRequestDTO,
    PasswordResetRequestResponseDTO,
    UserResponseDTO,
)

otp_router = APIRouter()


@otp_router.post(
    "/verify-email/send",
    response_model=StandardResponseEnvelope[EmailVerificationSendResponseDTO],
)
async def send_verification_otp(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[EmailVerificationSendResponseDTO]:
    """Generates and dispatches a single-use 6-digit email verification OTP."""
    result = await otp_service.send_email_verification_otp(db, user=current_user)
    return StandardResponseEnvelope(data=EmailVerificationSendResponseDTO(**result))


@otp_router.post(
    "/verify-email/confirm",
    response_model=StandardResponseEnvelope[UserResponseDTO],
)
async def confirm_verification_otp(
    payload: EmailVerificationConfirmDTO,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[UserResponseDTO]:
    """Validates a single-use email verification OTP and activates user.is_verified."""
    updated_user = await otp_service.confirm_email_verification_otp(
        db,
        user=current_user,
        otp_code=payload.otp_code,
    )
    return StandardResponseEnvelope(data=UserResponseDTO.model_validate(updated_user))


@otp_router.post(
    "/password-reset/request",
    response_model=StandardResponseEnvelope[PasswordResetRequestResponseDTO],
)
async def request_password_reset(
    payload: PasswordResetRequestDTO,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[PasswordResetRequestResponseDTO]:
    """Dispatches a single-use password reset verification OTP without disclosing account existence."""
    iam_sec.require_verified_captcha_token(payload.captcha_token)
    client_ip = request.client.host if request.client else "unknown"
    result = await otp_service.request_password_reset_otp(
        db,
        email=payload.email,
        client_ip=client_ip,
    )
    return StandardResponseEnvelope(data=PasswordResetRequestResponseDTO(**result))


@otp_router.post(
    "/password-reset/confirm",
    response_model=StandardResponseEnvelope[PasswordResetConfirmResponseDTO],
)
async def confirm_password_reset(
    payload: PasswordResetConfirmDTO,
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[PasswordResetConfirmResponseDTO]:
    """Verifies a single-use password reset OTP and securely resets the account password."""
    result = await otp_service.confirm_password_reset_otp(
        db,
        email=payload.email,
        otp_code=payload.otp_code,
        new_password=payload.new_password,
    )
    return StandardResponseEnvelope(data=PasswordResetConfirmResponseDTO(**result))


@otp_router.get(
    "/email-logs",
    response_model=StandardResponseEnvelope[list[EmailDeliveryLogDTO]],
)
async def get_my_email_delivery_logs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[list[EmailDeliveryLogDTO]]:
    """Lists recent sanitized email delivery audit logs for the authenticated user."""
    logs = await otp_service.list_user_email_logs(db, user_id=current_user.id)
    return StandardResponseEnvelope(
        data=[EmailDeliveryLogDTO.model_validate(item) for item in logs]
    )
