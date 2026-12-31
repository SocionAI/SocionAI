"""
Identity Authentication Services: Registration, Login, Token Refresh & Profile Lookup.
"""

import hmac
import uuid
from asyncio import to_thread

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import ROLE_PERMISSIONS, PermissionDeniedException, PlatformAdminRole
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
            effective_permissions=sorted(ROLE_PERMISSIONS.get(mem.role, set())),
        )
        for org, mem in rows
    ]


async def register_user(
    db: AsyncSession,
    dto: UserRegisterDTO,
    is_platform_admin: bool = False,
    *,
    client_ip: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """Registers a new user account, records consents, and applies persona approval policy."""
    from datetime import datetime, timezone

    from app.common.sms import normalize_e164
    from app.modules.identity.verification_models import (
        AccountApprovalRequest,
        AccountLifecycleStatus,
        ApprovalStatus,
        UserConsent,
    )

    requested_persona = (dto.requested_persona or "CUSTOMER").strip().upper()
    if not is_platform_admin and requested_persona not in {"CUSTOMER", "PARTNER"}:
        raise PermissionDeniedException("identity:self_assign_privileged_role")

    normalized_email = dto.email.strip().lower()
    existing_stmt = select(User).where(
        func.lower(User.email) == normalized_email,
        User.is_deleted.is_(False),
    )
    if (await db.execute(existing_stmt)).scalar_one_or_none():
        raise ConflictException(f"An account with email '{normalized_email}' already exists.")

    normalized_phone: str | None = None
    if dto.phone_e164 and dto.phone_e164.strip():
        normalized_phone = normalize_e164(dto.phone_e164)
        phone_exists = (
            await db.execute(
                select(User).where(
                    User.phone_e164 == normalized_phone,
                    User.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if phone_exists is not None:
            raise ConflictException("An account with this mobile number already exists.")

    now = datetime.now(timezone.utc)
    initial_status = (
        AccountLifecycleStatus.ACTIVE.value
        if is_platform_admin
        else AccountLifecycleStatus.EMAIL_VERIFICATION_PENDING.value
    )
    user = User(
        id=uuid.uuid4(),
        email=normalized_email,
        phone_e164=normalized_phone,
        password_hash=await to_thread(hash_password, dto.password),
        full_name=dto.full_name.strip(),
        is_active=True,
        is_verified=False,
        account_status=initial_status,
        requested_persona="ADMIN" if is_platform_admin else requested_persona,
        terms_accepted_at=now if dto.terms_accepted else None,
        privacy_accepted_at=now if dto.privacy_accepted else None,
        consent_version=dto.consent_version,
        is_platform_admin=is_platform_admin,
        platform_role=PlatformAdminRole.SUPER_ADMIN.value if is_platform_admin else None,
    )
    db.add(user)
    await db.flush()
    from app.modules.identity.iam_security_service import record_password_history

    await record_password_history(db, user.id, user.password_hash)

    # Record auditable Terms & Privacy consents when supplied.
    for consent_type, accepted in (
        ("TERMS", bool(dto.terms_accepted)),
        ("PRIVACY", bool(dto.privacy_accepted)),
    ):
        if accepted:
            db.add(
                UserConsent(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    organization_id=None,
                    consent_type=consent_type,
                    document_version=dto.consent_version,
                    accepted=True,
                    accepted_at=now,
                    ip_address=client_ip,
                    user_agent=(user_agent or "")[:512] or None,
                    source_app=dto.source_app,
                )
            )

    created_org_id: uuid.UUID | None = None
    if dto.organization_name:
        target_org_type = "AGENCY" if requested_persona == "PARTNER" else dto.org_type
        org_dto = OrganizationCreateDTO(
            name=dto.organization_name.strip(),
            org_type=target_org_type,
            primary_email=normalized_email,
        )
        org = await tenancy_services.create_organization(db, org_dto, user, commit=False)
        created_org_id = getattr(org, "id", None)

    # Partner accounts require admin approval before role activation (no active privileges yet).
    if not is_platform_admin and requested_persona == "PARTNER":
        db.add(
            AccountApprovalRequest(
                id=uuid.uuid4(),
                user_id=user.id,
                organization_id=created_org_id,
                requested_persona="PARTNER",
                requested_role="OWNER",
                status=ApprovalStatus.PENDING.value,
                submitted_at=now,
                metadata_json={"source_app": dto.source_app or "partner_portal"},
            )
        )

    orgs = await list_user_organization_summaries(db, user.id)
    await db.commit()
    await db.refresh(user)
    return user, orgs


async def bootstrap_first_platform_admin(
    db: AsyncSession,
    dto: UserRegisterDTO,
    bootstrap_token: str | None,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """Bootstraps the initial platform administrator only if none exists yet."""
    configured_token = settings.BOOTSTRAP_ADMIN_TOKEN.get_secret_value()
    if (
        not configured_token
        or not bootstrap_token
        or not hmac.compare_digest(configured_token.encode(), bootstrap_token.encode())
    ):
        raise PermissionDeniedException("platform:bootstrap")

    # Serialize the existence check and creation until register_user commits.
    await db.execute(text("SELECT pg_advisory_xact_lock(731924601)"))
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
        organization_name=dto.organization_name or "SocionAI Platform Administration",
        org_type="ENTERPRISE",
    )
    return await register_user(db, bootstrap_dto, is_platform_admin=True)


async def authenticate_user(
    db: AsyncSession,
    dto: UserLoginDTO,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """Authenticate credentials, enforce account lockouts, and upgrade legacy hashes."""
    from datetime import datetime, timedelta, timezone

    raw_identifier = (dto.identifier or (str(dto.email) if dto.email else "")).strip()
    if not raw_identifier:
        raise BasePlatformException(
            message="Email or mobile number is required.",
            code="UNAUTHORIZED",
            status_code=401,
        )
    if "@" in raw_identifier:
        stmt = select(User).where(
            func.lower(User.email) == raw_identifier.lower(),
            User.is_deleted.is_(False),
        )
    else:
        from app.common.sms import normalize_e164

        try:
            normalized_phone = normalize_e164(raw_identifier)
        except Exception as err:
            raise BasePlatformException(
                message="Invalid email or mobile number.",
                code="UNAUTHORIZED",
                status_code=401,
            ) from err
        stmt = select(User).where(
            User.phone_e164 == normalized_phone,
            User.phone_verified_at.is_not(None),
            User.is_deleted.is_(False),
        )
    user = (await db.execute(stmt)).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if user and getattr(user, "locked_until", None) is not None:
        locked_until = user.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise BasePlatformException(
                message="Account temporarily locked due to repeated failed login attempts.",
                code="ACCOUNT_LOCKED",
                status_code=423,
            )

    if not user or not await to_thread(verify_password, dto.password, user.password_hash):
        if user is not None and hasattr(user, "failed_login_attempts"):
            attempts = int(getattr(user, "failed_login_attempts", 0) or 0) + 1
            user.failed_login_attempts = attempts
            if attempts >= 5:
                user.locked_until = now + timedelta(minutes=15)
            await db.flush()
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
    if hasattr(user, "failed_login_attempts"):
        user.failed_login_attempts = 0
        user.locked_until = None
    if not user.password_hash.startswith("$argon2id$"):
        user.password_hash = await to_thread(hash_password, dto.password)
    if getattr(user, "mfa_enabled", False):
        from app.modules.identity.iam_security_service import verify_user_mfa_challenge

        await verify_user_mfa_challenge(db, user, dto.mfa_code)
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
    token_version = payload.get("tv")
    if token_version is not None and int(token_version) != int(
        getattr(user, "token_version", 1) or 1
    ):
        raise BasePlatformException(
            message="Refresh session has been revoked.",
            code="SESSION_REVOKED",
            status_code=401,
        )
    orgs = await list_user_organization_summaries(db, user.id)
    return user, orgs


def build_token_pair(user: User) -> tuple[str, str, int]:
    """Generates access and refresh tokens plus expiration seconds."""
    claims = {
        "is_platform_admin": bool(user.is_platform_admin),
        "platform_role": user.platform_role,
        "email": user.email,
        "tv": int(getattr(user, "token_version", 1) or 1),
    }
    access = create_access_token(subject=user.id, extra_claims=claims)
    refresh = create_refresh_token(subject=user.id, extra_claims=claims)
    expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return access, refresh, expires_in


async def get_platform_users_overview(
    db: AsyncSession,
    *,
    limit: int = 100,
    offset: int = 0,
    search: str | None = None,
) -> dict[str, object]:
    """Platform-admin user & RBAC directory summary without cross-module raw SQL leaks."""
    from app.modules.tenancy.models import MembershipStatus, OrganizationMembership

    base_stmt = select(User).where(User.is_deleted.is_(False))
    if search and search.strip():
        pat = f"%{search.strip().lower()}%"
        base_stmt = base_stmt.where(
            func.lower(User.email).like(pat) | func.lower(User.full_name).like(pat)
        )

    total_users = int(
        (await db.execute(select(func.count(User.id)).where(User.is_deleted.is_(False)))).scalar()
        or 0
    )
    active_users = int(
        (
            await db.execute(
                select(func.count(User.id)).where(
                    User.is_deleted.is_(False), User.is_active.is_(True)
                )
            )
        ).scalar()
        or 0
    )
    admin_users = int(
        (
            await db.execute(
                select(func.count(User.id)).where(
                    User.is_deleted.is_(False), User.is_platform_admin.is_(True)
                )
            )
        ).scalar()
        or 0
    )

    users = list(
        (await db.execute(base_stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)))
        .scalars()
        .all()
    )
    user_ids = [u.id for u in users]
    org_counts: dict[uuid.UUID, int] = {}
    if user_ids:
        cnt_rows = (
            await db.execute(
                select(
                    OrganizationMembership.user_id,
                    func.count(OrganizationMembership.id),
                )
                .where(
                    OrganizationMembership.user_id.in_(user_ids),
                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                )
                .group_by(OrganizationMembership.user_id)
            )
        ).all()
        org_counts = {uid: int(cnt) for uid, cnt in cnt_rows}

    return {
        "total_users": total_users,
        "active_users": active_users,
        "platform_admins": admin_users,
        "items": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "is_active": u.is_active,
                "is_verified": u.is_verified,
                "is_platform_admin": u.is_platform_admin,
                "platform_role": u.platform_role,
                "created_at": u.created_at,
                "organizations_count": org_counts.get(u.id, 0),
            }
            for u in users
        ],
    }


async def update_platform_user_role(
    db: AsyncSession,
    *,
    actor: User,
    target_user_id: uuid.UUID,
    is_platform_admin: bool,
    platform_role: str | None,
) -> User:
    """Assigns or updates platform administration role (Super Admin only)."""
    from app.core.exceptions import ResourceNotFoundException, ValidationException

    if not actor.is_platform_admin or actor.platform_role != PlatformAdminRole.SUPER_ADMIN.value:
        raise PermissionDeniedException("platform:users_manage")
    if target_user_id == actor.id:
        raise ValidationException("Administrators cannot change their own platform role.")

    if platform_role is not None:
        allowed = {r.value for r in PlatformAdminRole}
        if platform_role not in allowed:
            raise ValidationException(
                f"Invalid platform_role '{platform_role}'. Allowed: {', '.join(sorted(allowed))}"
            )
    user = (
        await db.execute(select(User).where(User.id == target_user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if user is None:
        raise ResourceNotFoundException("User", str(target_user_id))

    user.is_platform_admin = is_platform_admin
    user.platform_role = (
        (platform_role or PlatformAdminRole.OPS_ADMIN.value) if is_platform_admin else None
    )
    await db.flush()
    return user


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    """Returns an active, non-deleted user by UUID or None if absent."""
    return (
        await db.execute(
            select(User).where(
                User.id == user_id,
                User.is_deleted.is_(False),
                User.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
