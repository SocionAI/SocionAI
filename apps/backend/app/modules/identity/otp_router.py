"""
FastAPI Sub-Router for Email & Mobile OTP Verification, Password Reset, Verification Status & Audit Logs.
Included inside identity.router under /api/v1/auth.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.common.sms import mask_phone_e164
from app.core.database import get_db_session
from app.core.exceptions import BasePlatformException, ValidationException
from app.core.tenancy import get_current_user
from app.modules.identity import auth_challenge_service as auth_ch
from app.modules.identity import iam_security_service as iam_sec
from app.modules.identity import mobile_otp_service, otp_service, services
from app.modules.identity.models import User
from app.modules.identity.schemas import (
    AuthChallengeResponseDTO,
    AuthChallengeSendOtpDTO,
    AuthChallengeStatusDTO,
    AuthChallengeVerifyOtpDTO,
    AuthSessionResponseDTO,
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


class MobileOtpSendDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone_e164: str | None = Field(default=None, max_length=24)


class MobileOtpSendResponseDTO(BaseModel):
    already_verified: bool = False
    challenge_id: uuid.UUID | None = None
    expires_in_seconds: int
    cooldown_seconds: int
    delivery_status: str
    masked_phone: str


class MobileOtpConfirmDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    otp_code: str = Field(min_length=6, max_length=6)


class SmsDeliveryLogDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    recipient_phone_masked: str
    category: str
    template_key: str
    provider_key: str
    external_message_id: str
    delivery_status: str
    sanitized_error: str | None = None
    sent_at: datetime | None = None
    created_at: datetime | None = None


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
    "/verify-mobile/send",
    response_model=StandardResponseEnvelope[MobileOtpSendResponseDTO],
)
async def send_mobile_otp(
    payload: MobileOtpSendDTO,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[MobileOtpSendResponseDTO]:
    """Generates and dispatches a single-use 6-digit SMS OTP for mobile verification."""
    result = await mobile_otp_service.send_mobile_verification_otp(
        db,
        user=current_user,
        phone_e164=payload.phone_e164,
    )
    return StandardResponseEnvelope(data=MobileOtpSendResponseDTO(**result))


@otp_router.post(
    "/verify-mobile/confirm",
    response_model=StandardResponseEnvelope[UserResponseDTO],
)
async def confirm_mobile_otp(
    payload: MobileOtpConfirmDTO,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[UserResponseDTO]:
    """Validates a single-use SMS OTP and marks phone_verified_at."""
    updated_user = await mobile_otp_service.confirm_mobile_verification_otp(
        db,
        user=current_user,
        otp_code=payload.otp_code,
    )
    return StandardResponseEnvelope(data=UserResponseDTO.model_validate(updated_user))


@otp_router.get(
    "/verification-status",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def get_verification_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[dict[str, Any]]:
    """Returns email/mobile/MFA/approval verification status and missing steps for caller."""
    summary = await mobile_otp_service.get_verification_status_summary(db, current_user)
    return StandardResponseEnvelope(data=summary)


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
    await iam_sec.require_verified_captcha_token_async(payload.captcha_token)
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


@otp_router.get(
    "/sms-logs",
    response_model=StandardResponseEnvelope[list[SmsDeliveryLogDTO]],
)
async def get_my_sms_delivery_logs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[list[SmsDeliveryLogDTO]]:
    """Lists recent sanitized SMS delivery audit logs for the authenticated user."""
    logs = await mobile_otp_service.list_user_sms_logs(db, user_id=current_user.id)
    return StandardResponseEnvelope(
        data=[SmsDeliveryLogDTO.model_validate(item) for item in logs]
    )


def _challenge_dto(
    *,
    challenge_token: str,
    state: dict[str, Any],
    user: User,
    cooldown_seconds: int = 60,
    delivery_status: str = "PENDING",
) -> AuthChallengeResponseDTO:
    import time

    remaining = max(0, int(state.get("exp") or 0) - int(time.time()))
    return AuthChallengeResponseDTO(
        otp_required=True,
        challenge_token=challenge_token,
        challenge_purpose=str(state.get("purpose") or "LOGIN"),
        required_channels=list(state.get("required_channels") or []),
        email_verified=bool(state.get("email_verified")),
        mobile_verified=bool(state.get("mobile_verified")),
        masked_email=otp_service.mask_email(user.email),
        masked_phone=mask_phone_e164(user.phone_e164) if user.phone_e164 else None,
        expires_in_seconds=remaining,
        cooldown_seconds=cooldown_seconds,
        delivery_status=delivery_status,
        account_status=str(getattr(user, "account_status", None) or "EMAIL_VERIFICATION_PENDING"),
    )


@otp_router.post(
    "/challenge/status",
    response_model=StandardResponseEnvelope[AuthChallengeResponseDTO],
)
async def get_auth_challenge_status(
    payload: AuthChallengeStatusDTO,
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[AuthChallengeResponseDTO]:
    """Returns pending OTP steps for an opaque Login/Registration challenge (no session issued)."""
    state = await auth_ch.get_auth_challenge(payload.challenge_token)
    user = await services.get_user_by_id(db, uuid.UUID(str(state["user_id"])))
    if user is None:
        raise BasePlatformException(
            message="Authentication challenge user not found.",
            code="AUTH_CHALLENGE_INVALID",
            status_code=401,
        )
    return StandardResponseEnvelope(
        data=_challenge_dto(challenge_token=payload.challenge_token, state=state, user=user)
    )


@otp_router.post(
    "/challenge/send-otp",
    response_model=StandardResponseEnvelope[AuthChallengeResponseDTO],
)
async def send_auth_challenge_otp(
    payload: AuthChallengeSendOtpDTO,
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[AuthChallengeResponseDTO]:
    """Dispatches or resends an Email or Mobile OTP bound to an active Login/Registration challenge."""
    state = await auth_ch.get_auth_challenge(payload.challenge_token)
    user = await services.get_user_by_id(db, uuid.UUID(str(state["user_id"])))
    if user is None:
        raise BasePlatformException(
            message="Authentication challenge user not found.",
            code="AUTH_CHALLENGE_INVALID",
            status_code=401,
        )
    purpose = str(state.get("purpose") or "LOGIN")
    channel = payload.channel
    if channel == "email":
        if purpose == "REGISTER":
            res = await otp_service.send_email_verification_otp(db, user=user)
        else:
            res = await otp_service.send_login_email_otp(db, user=user)
        cooldown = int(res.get("cooldown_seconds") or 60)
        delivery_status = str(res.get("delivery_status") or "SENT")
    elif channel == "mobile":
        res = await mobile_otp_service.send_mobile_verification_otp(
            db,
            user=user,
            phone_e164=payload.phone_e164 or user.phone_e164,
        )
        cooldown = int(res.get("cooldown_seconds") or 60)
        delivery_status = str(res.get("delivery_status") or "SENT")
    else:
        raise ValidationException("Unsupported OTP channel.")

    await db.refresh(user)
    return StandardResponseEnvelope(
        data=_challenge_dto(
            challenge_token=payload.challenge_token,
            state=state,
            user=user,
            cooldown_seconds=cooldown,
            delivery_status=delivery_status,
        )
    )


@otp_router.post(
    "/challenge/verify-otp",
    response_model=StandardResponseEnvelope[AuthSessionResponseDTO | AuthChallengeResponseDTO],
)
async def verify_auth_challenge_otp(
    payload: AuthChallengeVerifyOtpDTO,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[AuthSessionResponseDTO | AuthChallengeResponseDTO]:
    """
    Verifies Email or Mobile OTP for an active Login/Registration challenge.
    Issues a full JWT session and refresh cookie ONLY once ALL required channels succeed.
    """
    from app.modules.identity.router import _session_envelope

    state = await auth_ch.get_auth_challenge(payload.challenge_token)
    user = await services.get_user_by_id(db, uuid.UUID(str(state["user_id"])))
    if user is None:
        raise BasePlatformException(
            message="Authentication challenge user not found.",
            code="AUTH_CHALLENGE_INVALID",
            status_code=401,
        )
    purpose = str(state.get("purpose") or "LOGIN")
    if payload.channel == "email":
        if purpose == "REGISTER":
            user = await otp_service.confirm_email_verification_otp(
                db, user=user, otp_code=payload.otp_code
            )
        else:
            await otp_service.confirm_login_email_otp(db, user=user, otp_code=payload.otp_code)
        state["email_verified"] = True
    elif payload.channel == "mobile":
        user = await mobile_otp_service.confirm_mobile_verification_otp(
            db, user=user, otp_code=payload.otp_code
        )
        state["mobile_verified"] = True
    else:
        raise ValidationException("Unsupported OTP channel.")

    await db.refresh(user)
    if not auth_ch.is_challenge_complete(state):
        await auth_ch.update_auth_challenge(payload.challenge_token, state)
        return StandardResponseEnvelope(
            data=_challenge_dto(
                challenge_token=payload.challenge_token,
                state=state,
                user=user,
                delivery_status="PARTIAL_VERIFIED",
            )
        )

    await auth_ch.consume_auth_challenge(payload.challenge_token)
    orgs = await services.list_user_organization_summaries(db, user.id)
    envelope = _session_envelope(response, user, orgs)
    await iam_sec.record_user_session(
        db,
        user.id,
        envelope.data.refresh_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return envelope
