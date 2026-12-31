"""
RESTful Authentication Endpoints (/api/v1/auth/*).
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.exceptions import BasePlatformException
from app.core.security import decode_access_token
from app.core.tenancy import get_current_user
from app.modules.identity import auth_challenge_service as auth_ch
from app.modules.identity import iam_security_service as iam_sec
from app.modules.identity import mobile_otp_service, otp_service, services
from app.modules.identity.iam_security_router import router as iam_security_router
from app.modules.identity.models import User
from app.modules.identity.schemas import (
    AuthChallengeResponseDTO,
    AuthSessionCheckDTO,
    AuthSessionResponseDTO,
    RefreshTokenDTO,
    UserLoginDTO,
    UserMeResponseDTO,
    UserRegisterDTO,
    UserResponseDTO,
)

router = APIRouter(prefix="/auth", tags=["Identity & Authentication"])
logger = logging.getLogger(__name__)
settings = get_settings()


def _attach_session_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    is_secure = settings.ENVIRONMENT in ("qa", "staging", "production")
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=is_secure,
        samesite="strict",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=is_secure,
        samesite="strict",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


def _session_envelope(
    response: Response, user: User, orgs: list
) -> StandardResponseEnvelope[AuthSessionResponseDTO]:
    access_token, refresh_token, expires_in = services.build_token_pair(user)
    _attach_session_cookies(response, access_token, refresh_token)
    default_org_id = orgs[0].organization_id if orgs else None
    return StandardResponseEnvelope(
        data=AuthSessionResponseDTO(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
            user=UserResponseDTO.model_validate(user),
            organizations=orgs,
            default_organization_id=default_org_id,
        )
    )


@router.post(
    "/register",
    response_model=StandardResponseEnvelope[AuthChallengeResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Register New User Account (OTP Verification Required)",
)
async def register_endpoint(
    dto: UserRegisterDTO,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AuthChallengeResponseDTO]:
    """Creates an unverified user and issues an opaque OTP challenge (zero JWT until Email + Mobile OTP succeed)."""
    from app.common.sms import mask_phone_e164

    await iam_sec.require_verified_captcha_token_async(dto.captcha_token)
    user, _orgs = await services.register_user(
        db,
        dto,
        client_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    email_res = await otp_service.send_email_verification_otp(db, user=user)
    delivery_status = str(email_res.get("delivery_status") or "SENT")
    if user.phone_e164:
        try:
            await mobile_otp_service.send_mobile_verification_otp(
                db, user=user, phone_e164=user.phone_e164
            )
        except Exception:
            pass
    challenge_token, state = await auth_ch.create_auth_challenge(
        user_id=user.id,
        purpose="REGISTER",
        required_channels=["email", "mobile"],
        email_verified=bool(user.is_verified),
        mobile_verified=bool(getattr(user, "phone_verified_at", None)),
    )
    return StandardResponseEnvelope(
        data=AuthChallengeResponseDTO(
            otp_required=True,
            challenge_token=challenge_token,
            challenge_purpose="REGISTER",
            required_channels=list(state["required_channels"]),
            email_verified=bool(state["email_verified"]),
            mobile_verified=bool(state["mobile_verified"]),
            masked_email=otp_service.mask_email(user.email),
            masked_phone=mask_phone_e164(user.phone_e164) if user.phone_e164 else None,
            expires_in_seconds=auth_ch.REGISTER_CHALLENGE_TTL_SECONDS,
            cooldown_seconds=int(email_res.get("cooldown_seconds") or 60),
            delivery_status=delivery_status,
            account_status=str(getattr(user, "account_status", None) or "EMAIL_VERIFICATION_PENDING"),
        )
    )


@router.post(
    "/bootstrap-admin",
    response_model=StandardResponseEnvelope[AuthSessionResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Bootstrap Initial Platform Administrator",
)
async def bootstrap_admin_endpoint(
    dto: UserRegisterDTO,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    bootstrap_token: Annotated[str | None, Header(alias="X-Bootstrap-Token")] = None,
) -> StandardResponseEnvelope[AuthSessionResponseDTO]:
    """Creates the initial platform admin account when none exists in the database."""
    user, orgs = await services.bootstrap_first_platform_admin(db, dto, bootstrap_token)
    return _session_envelope(response, user, orgs)


@router.post(
    "/login",
    response_model=StandardResponseEnvelope[AuthChallengeResponseDTO],
    summary="Authenticate User Credentials (OTP Challenge Required)",
)
async def login_endpoint(
    dto: UserLoginDTO,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AuthChallengeResponseDTO]:
    """Authenticates password (+ TOTP MFA when enrolled) and dispatches mandatory login OTP (zero JWT until verified)."""
    from app.common.sms import mask_phone_e164

    await iam_sec.require_verified_captcha_token_async(dto.captcha_token)
    user, _orgs = await services.authenticate_user(db, dto)
    email_res = await otp_service.send_login_email_otp(db, user=user)
    challenge_token, state = await auth_ch.create_auth_challenge(
        user_id=user.id,
        purpose="LOGIN",
        required_channels=["email"],
        email_verified=False,
        mobile_verified=bool(getattr(user, "phone_verified_at", None)),
    )
    return StandardResponseEnvelope(
        data=AuthChallengeResponseDTO(
            otp_required=True,
            challenge_token=challenge_token,
            challenge_purpose="LOGIN",
            required_channels=list(state["required_channels"]),
            email_verified=False,
            mobile_verified=bool(state["mobile_verified"]),
            masked_email=otp_service.mask_email(user.email),
            masked_phone=mask_phone_e164(user.phone_e164) if user.phone_e164 else None,
            expires_in_seconds=auth_ch.LOGIN_CHALLENGE_TTL_SECONDS,
            cooldown_seconds=int(email_res.get("cooldown_seconds") or 60),
            delivery_status=str(email_res.get("delivery_status") or "SENT"),
            account_status=str(getattr(user, "account_status", None) or "ACTIVE"),
        )
    )


@router.post(
    "/refresh",
    response_model=StandardResponseEnvelope[AuthSessionResponseDTO],
    summary="Refresh Authentication Session",
)
async def refresh_endpoint(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: RefreshTokenDTO | None = None,
    refresh_token_cookie: Annotated[str | None, Cookie(alias="refresh_token")] = None,
) -> StandardResponseEnvelope[AuthSessionResponseDTO]:
    """Issues a fresh access/refresh token pair from a valid refresh token."""
    raw_token = (dto.refresh_token if dto else None) or refresh_token_cookie
    if not raw_token:
        raise BasePlatformException(
            message="Refresh token is required.",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    user, orgs = await services.refresh_user_session(db, raw_token)
    return _session_envelope(response, user, orgs)


@router.post(
    "/logout",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Logout Active Session",
)
async def logout_endpoint(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    access_token_cookie: Annotated[str | None, Cookie(alias="access_token")] = None,
    refresh_token_cookie: Annotated[str | None, Cookie(alias="refresh_token")] = None,
) -> StandardResponseEnvelope[dict[str, str]]:
    """Revokes active user session/tokens when present and clears authentication cookies."""
    user_id_raw: str | None = None
    if access_token_cookie:
        try:
            payload = decode_access_token(access_token_cookie)
            if payload.get("type") == "access" and payload.get("sub"):
                user_id_raw = str(payload["sub"])
        except Exception:
            user_id_raw = None
    if not user_id_raw and refresh_token_cookie:
        try:
            payload = decode_access_token(refresh_token_cookie)
            if payload.get("type") == "refresh" and payload.get("sub"):
                user_id_raw = str(payload["sub"])
        except Exception:
            user_id_raw = None

    if user_id_raw:
        try:
            user = await services.get_user_by_id(db, uuid.UUID(user_id_raw))
            if user is not None:
                await iam_sec.revoke_all_user_sessions(db, user)
        except Exception as exc:
            logger.debug("Logout session revocation skipped: %s", type(exc).__name__)

    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/api/v1/auth")
    return StandardResponseEnvelope(data={"message": "Logged out successfully."})


@router.get(
    "/session",
    response_model=StandardResponseEnvelope[AuthSessionCheckDTO],
    summary="Check Cookie Session State Without 401 Noise",
)
async def get_session_check_endpoint(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    access_token_cookie: Annotated[str | None, Cookie(alias="access_token")] = None,
    refresh_token_cookie: Annotated[str | None, Cookie(alias="refresh_token")] = None,
) -> StandardResponseEnvelope[AuthSessionCheckDTO]:
    """Returns authenticated user/orgs if valid session cookies exist, or authenticated=False."""
    if access_token_cookie:
        try:
            payload = decode_access_token(access_token_cookie)
            user_id = payload.get("sub")
            if user_id:
                user = (
                    await db.execute(
                        select(User).where(
                            User.id == uuid.UUID(str(user_id)),
                            User.is_deleted.is_(False),
                        )
                    )
                ).scalar_one_or_none()
                if user and user.is_active:
                    token_version = payload.get("tv")
                    if token_version is not None and int(token_version) != int(
                        getattr(user, "token_version", 1) or 1
                    ):
                        user = None
                if user and user.is_active:
                    orgs = await services.list_user_organization_summaries(db, user.id)
                    return StandardResponseEnvelope(
                        data=AuthSessionCheckDTO(
                            authenticated=True,
                            user=UserResponseDTO.model_validate(user),
                            organizations=orgs,
                        )
                    )
        except Exception as exc:
            logger.debug("Session check access cookie ignored: %s", type(exc).__name__)

    if refresh_token_cookie:
        try:
            user, orgs = await services.refresh_user_session(db, refresh_token_cookie)
            access_token, refresh_token, _ = services.build_token_pair(user)
            _attach_session_cookies(response, access_token, refresh_token)
            return StandardResponseEnvelope(
                data=AuthSessionCheckDTO(
                    authenticated=True,
                    user=UserResponseDTO.model_validate(user),
                    organizations=orgs,
                )
            )
        except Exception:
            pass

    return StandardResponseEnvelope(data=AuthSessionCheckDTO(authenticated=False))


@router.get(
    "/me",
    response_model=StandardResponseEnvelope[UserMeResponseDTO],
    summary="Get Current User Profile & Organizations",
)
async def get_me_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UserMeResponseDTO]:
    """Returns authenticated user profile and active organization memberships."""
    orgs = await services.list_user_organization_summaries(db, current_user.id)
    return StandardResponseEnvelope(
        data=UserMeResponseDTO(
            user=UserResponseDTO.model_validate(current_user),
            organizations=orgs,
        )
    )


router.include_router(iam_security_router)


from app.modules.identity.otp_router import otp_router  # noqa: E402

router.include_router(otp_router)
