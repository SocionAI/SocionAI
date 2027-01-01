"""
IAM Security Breadth Endpoints (/api/v1/auth/*):
MFA (TOTP), Password Policy & History, Sessions, CAPTCHA, Apple Sign-In, Role Simulator.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.exceptions import BasePlatformException
from app.core.tenancy import (
    TenantContext,
    get_current_user,
    require_permission,
    require_platform_admin,
)
from app.modules.identity import iam_security_service as iam_sec
from app.modules.identity import services
from app.modules.identity.models import User
from app.modules.identity.schemas import (
    AppleSignInDTO,
    AuthSessionResponseDTO,
    CaptchaChallengeRequestDTO,
    CaptchaChallengeResponseDTO,
    CaptchaVerifyDTO,
    CaptchaVerifyResponseDTO,
    ChangePasswordDTO,
    MfaCodeDTO,
    MfaEnrollResponseDTO,
    MfaStatusResponseDTO,
    PasswordPolicyDTO,
    RoleSimulatorRequestDTO,
    RoleSimulatorResponseDTO,
    UserResponseDTO,
    UserSessionDTO,
)

router = APIRouter(tags=["IAM & Security"])


@router.get(
    "/mfa/status",
    response_model=StandardResponseEnvelope[MfaStatusResponseDTO],
    summary="Get Current User MFA Status",
)
async def mfa_status_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MfaStatusResponseDTO]:
    enabled, verified_at, remaining = await iam_sec.get_mfa_status(db, current_user.id)
    return StandardResponseEnvelope(
        data=MfaStatusResponseDTO(
            is_enabled=enabled,
            verified_at=verified_at,
            remaining_recovery_codes=remaining,
        )
    )


@router.post(
    "/mfa/enroll",
    response_model=StandardResponseEnvelope[MfaEnrollResponseDTO],
    summary="Enroll TOTP MFA and Generate Recovery Codes",
)
async def mfa_enroll_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MfaEnrollResponseDTO]:
    secret, uri, recovery_codes = await iam_sec.enroll_mfa(db, current_user)
    return StandardResponseEnvelope(
        data=MfaEnrollResponseDTO(
            secret=secret,
            otpauth_uri=uri,
            recovery_codes=recovery_codes,
        )
    )


@router.post(
    "/mfa/verify",
    response_model=StandardResponseEnvelope[MfaStatusResponseDTO],
    summary="Verify TOTP Code and Activate MFA",
)
async def mfa_verify_endpoint(
    dto: MfaCodeDTO,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MfaStatusResponseDTO]:
    row = await iam_sec.verify_and_enable_mfa(db, current_user, dto.code)
    return StandardResponseEnvelope(
        data=MfaStatusResponseDTO(
            is_enabled=row.is_enabled,
            verified_at=row.verified_at,
            remaining_recovery_codes=len(row.recovery_codes_hashes or []),
        )
    )


@router.post(
    "/mfa/disable",
    response_model=StandardResponseEnvelope[MfaStatusResponseDTO],
    summary="Disable TOTP MFA",
)
async def mfa_disable_endpoint(
    dto: MfaCodeDTO,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MfaStatusResponseDTO]:
    await iam_sec.disable_mfa(db, current_user, dto.code)
    return StandardResponseEnvelope(
        data=MfaStatusResponseDTO(is_enabled=False, verified_at=None, remaining_recovery_codes=0)
    )


@router.get(
    "/password-policy",
    response_model=StandardResponseEnvelope[PasswordPolicyDTO],
    summary="Get Effective Password Policy",
)
async def get_password_policy_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    x_organization_id: Annotated[uuid.UUID | None, Header(alias="X-Organization-Id")] = None,
) -> StandardResponseEnvelope[PasswordPolicyDTO]:
    _ = current_user
    policy = await iam_sec.get_effective_password_policy(db, x_organization_id)
    return StandardResponseEnvelope(data=policy)


@router.put(
    "/password-policy",
    response_model=StandardResponseEnvelope[PasswordPolicyDTO],
    summary="Update Organization Password Policy",
)
async def update_password_policy_endpoint(
    dto: PasswordPolicyDTO,
    tenant_context: Annotated[TenantContext, Depends(require_permission("org:update"))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PasswordPolicyDTO]:
    row = await iam_sec.upsert_password_policy(db, tenant_context.organization.id, dto)
    return StandardResponseEnvelope(data=PasswordPolicyDTO.model_validate(row))


@router.post(
    "/change-password",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Change Password with Policy & History Enforcement",
)
async def change_password_endpoint(
    dto: ChangePasswordDTO,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    x_organization_id: Annotated[uuid.UUID | None, Header(alias="X-Organization-Id")] = None,
) -> StandardResponseEnvelope[dict[str, str]]:
    await iam_sec.change_user_password(
        db, current_user, dto.current_password, dto.new_password, x_organization_id
    )
    return StandardResponseEnvelope(data={"message": "Password updated successfully."})


@router.get(
    "/sessions",
    response_model=StandardResponseEnvelope[list[UserSessionDTO]],
    summary="List Active and Recent User Sessions",
)
async def list_sessions_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[UserSessionDTO]]:
    rows = await iam_sec.list_user_sessions(db, current_user.id)
    return StandardResponseEnvelope(data=[UserSessionDTO.model_validate(r) for r in rows])


@router.delete(
    "/sessions/{session_id}",
    response_model=StandardResponseEnvelope[UserSessionDTO],
    summary="Revoke a Specific User Session",
)
async def revoke_session_endpoint(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UserSessionDTO]:
    row = await iam_sec.revoke_user_session(db, current_user.id, session_id)
    return StandardResponseEnvelope(data=UserSessionDTO.model_validate(row))


@router.post(
    "/sessions/revoke-all",
    response_model=StandardResponseEnvelope[dict[str, int]],
    summary="Revoke All Active Sessions for Current User",
)
async def revoke_all_sessions_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, int]]:
    count = await iam_sec.revoke_all_user_sessions(db, current_user)
    return StandardResponseEnvelope(data={"revoked_count": count})


@router.post(
    "/captcha/challenge",
    response_model=StandardResponseEnvelope[CaptchaChallengeResponseDTO],
    summary="Issue Opaque Server-Side CAPTCHA Challenge",
)
async def captcha_challenge_endpoint(
    dto: CaptchaChallengeRequestDTO | None = None,
) -> StandardResponseEnvelope[CaptchaChallengeResponseDTO]:
    previous_token = dto.previous_token if dto else None
    challenge = await iam_sec.create_captcha_challenge_async(previous_token=previous_token)
    return StandardResponseEnvelope(data=challenge)


@router.post(
    "/captcha/verify",
    response_model=StandardResponseEnvelope[CaptchaVerifyResponseDTO],
    summary="Verify Opaque CAPTCHA Challenge (Case-Sensitive, Single-Use)",
)
async def captcha_verify_endpoint(
    dto: CaptchaVerifyDTO,
) -> StandardResponseEnvelope[CaptchaVerifyResponseDTO]:
    valid, verified_token = await iam_sec.verify_captcha_challenge_async(dto.token, dto.answer)
    if not valid:
        raise BasePlatformException(
            message="CAPTCHA verification failed. Check exact letter case and try again.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    return StandardResponseEnvelope(
        data=CaptchaVerifyResponseDTO(valid=True, verified_token=verified_token)
    )


@router.get(
    "/captcha/audio/{token}",
    summary="Get Spoken WAV Audio for Active Opaque CAPTCHA Token",
)
async def captcha_audio_endpoint(token: str) -> Response:
    wav_bytes = await iam_sec.get_captcha_audio_wav_async(token)
    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/captcha/image/{token}",
    summary="Get Raster PNG Image for Active Opaque CAPTCHA Token (Mobile Native)",
)
async def captcha_image_endpoint(token: str) -> Response:
    png_bytes = await iam_sec.get_captcha_image_png_async(token)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/apple/verify",
    response_model=StandardResponseEnvelope[AuthSessionResponseDTO],
    summary="Sign In with Apple Identity Token",
)
async def apple_signin_endpoint(
    dto: AppleSignInDTO,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AuthSessionResponseDTO]:
    user, orgs = await iam_sec.authenticate_apple_identity(
        db, dto, services.list_user_organization_summaries
    )
    access_token, refresh_token, expires_in = services.build_token_pair(user)
    from app.modules.identity.router import _attach_session_cookies

    _attach_session_cookies(response, access_token, refresh_token)
    await iam_sec.record_user_session(
        db,
        user.id,
        refresh_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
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
    "/role-simulator",
    response_model=StandardResponseEnvelope[RoleSimulatorResponseDTO],
    summary="Simulate Effective RBAC Permissions for a Role (Platform Admin)",
)
async def role_simulator_endpoint(
    dto: RoleSimulatorRequestDTO,
    _admin: Annotated[User, Depends(require_platform_admin)],
) -> StandardResponseEnvelope[RoleSimulatorResponseDTO]:
    return StandardResponseEnvelope(data=iam_sec.simulate_role_permissions(dto))
