"""
Identity Authentication Services: Registration, Login, Token Refresh & Profile Lookup.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ConflictException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.modules.identity.models import User
from app.modules.identity.schemas import (
    UserLoginDTO,
    UserOrganizationSummaryDTO,
    UserRegisterDTO,
)
from app.modules.tenancy import services as tenancy_services
from app.modules.tenancy.schemas import OrganizationCreateDTO

settings = get_settings()


async def list_user_organization_summaries(
    db: AsyncSession, user_id: uuid.UUID
) -> list[UserOrganizationSummaryDTO]:
    """Lists active organization memberships for session context bootstrapping."""
    from app.modules.tenancy.models import (
        MembershipStatus,
        Organization,
        OrganizationMembership,
    )

    stmt = (
        select(Organization, OrganizationMembership)
        .join(OrganizationMembership, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == MembershipStatus.ACTIVE.value,
            Organization.is_deleted.is_(False),
        )
        .order_by(Organization.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        UserOrganizationSummaryDTO(
            organization_id=org.id,
            organization_name=org.name,
            org_type=org.org_type,
            role=mem.role,
            status=org.status,
        )
        for org, mem in rows
    ]


async def register_user(
    db: AsyncSession,
    dto: UserRegisterDTO,
    is_platform_admin: bool = False,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """Registers a new user account and optionally provisions an initial organization."""
    normalized_email = dto.email.strip().lower()
    existing_stmt = select(User).where(
        func.lower(User.email) == normalized_email,
        User.is_deleted.is_(False),
    )
    if (await db.execute(existing_stmt)).scalar_one_or_none():
        raise ConflictException(f"An account with email '{normalized_email}' already exists.")

    user = User(
        id=uuid.uuid4(),
        email=normalized_email,
        password_hash=hash_password(dto.password),
        full_name=dto.full_name.strip(),
        is_active=True,
        is_verified=settings.ENABLE_SANDBOX_MODE,
        is_platform_admin=is_platform_admin,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    if dto.organization_name:
        org_dto = OrganizationCreateDTO(
            name=dto.organization_name.strip(),
            org_type=dto.org_type,
            primary_email=normalized_email,
        )
        await tenancy_services.create_organization(db, org_dto, user)

    orgs = await list_user_organization_summaries(db, user.id)
    return user, orgs


async def bootstrap_first_platform_admin(
    db: AsyncSession,
    dto: UserRegisterDTO,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """Bootstraps the initial platform administrator only if none exists yet."""
    admin_check = (
        select(User)
        .where(
            User.is_platform_admin.is_(True),
            User.is_deleted.is_(False),
        )
        .limit(1)
    )
    if (await db.execute(admin_check)).scalar_one_or_none():
        raise ConflictException("A platform administrator is already configured.")

    bootstrap_dto = UserRegisterDTO(
        email=dto.email,
        password=dto.password,
        full_name=dto.full_name,
        organization_name=dto.organization_name or "DAMCO Platform Administration",
        org_type="ENTERPRISE",
    )
    return await register_user(db, bootstrap_dto, is_platform_admin=True)


async def authenticate_user(
    db: AsyncSession,
    dto: UserLoginDTO,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """Authenticates user credentials via PBKDF2 verification."""
    normalized_email = dto.email.strip().lower()
    stmt = select(User).where(
        func.lower(User.email) == normalized_email,
        User.is_deleted.is_(False),
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user or not verify_password(dto.password, user.password_hash):
        raise BasePlatformException(
            message="Invalid email or password.",
            code="UNAUTHORIZED",
            status_code=401,
        )
    if not user.is_active:
        raise BasePlatformException(
            message="User account is disabled.",
            code="ACCOUNT_DISABLED",
            status_code=403,
        )
    orgs = await list_user_organization_summaries(db, user.id)
    return user, orgs


async def refresh_user_session(
    db: AsyncSession,
    raw_refresh_token: str,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """Validates a refresh JWT and reloads active user and organization context."""
    payload = decode_refresh_token(raw_refresh_token)
    if not payload or "sub" not in payload:
        raise BasePlatformException(
            message="Invalid or expired refresh token.",
            code="UNAUTHORIZED",
            status_code=401,
        )
    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError as err:
        raise BasePlatformException(
            message="Invalid subject in refresh token.",
            code="UNAUTHORIZED",
            status_code=401,
        ) from err

    stmt = select(User).where(User.id == user_id, User.is_deleted.is_(False))
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user or not user.is_active:
        raise BasePlatformException(
            message="User account is inactive or missing.",
            code="UNAUTHORIZED",
            status_code=401,
        )
    orgs = await list_user_organization_summaries(db, user.id)
    return user, orgs


def build_token_pair(user: User) -> tuple[str, str, int]:
    """Generates access and refresh tokens plus expiration seconds."""
    claims = {"is_platform_admin": bool(user.is_platform_admin), "email": user.email}
    access = create_access_token(subject=user.id, extra_claims=claims)
    refresh = create_refresh_token(subject=user.id, extra_claims=claims)
    expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return access, refresh, expires_in
