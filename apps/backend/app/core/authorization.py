"""
Scoped Role-Based Access Control (RBAC) & Permission Matrices.
"""

from enum import Enum
from typing import Any

from app.core.exceptions import BasePlatformException


class Permission(str, Enum):
    # Organization lifecycle
    ORG_VIEW = "org:view"
    ORG_UPDATE = "org:update"
    ORG_SUSPEND = "org:suspend"
    ORG_TRANSFER_OWNERSHIP = "org:transfer_ownership"
    ORG_DELETE = "org:delete"

    # Members & Invitations
    MEMBERS_VIEW = "members:view"
    MEMBERS_INVITE = "members:invite"
    MEMBERS_MANAGE = "members:manage"
    MEMBERS_REMOVE = "members:remove"

    # Teams
    TEAMS_VIEW = "teams:view"
    TEAMS_MANAGE = "teams:manage"

    # Agency delegation & Relationships
    AGENCY_REQUEST = "agency:request"
    AGENCY_MANAGE = "agency:manage"
    AGENCY_ASSIGN = "agency:assign"

    # Audit
    AUDIT_READ = "audit:read"

    # Scoped Channel & Content Permissions (Publishing, Analytics, Reviews, Comments)
    POSTS_VIEW = "posts:view"
    POSTS_PUBLISH = "posts:publish"
    ANALYTICS_VIEW = "analytics:view"
    REVIEWS_VIEW = "reviews:view"
    REVIEWS_REPLY = "reviews:reply"
    COMMENTS_VIEW = "comments:view"
    COMMENTS_MODERATE = "comments:moderate"

    # Commercial Billing, Subscriptions & Invoicing
    BILLING_VIEW = "billing:view"
    BILLING_MANAGE = "billing:manage"
    PLANS_MANAGE = "plans:manage"
    SUBSCRIPTIONS_MANAGE = "subscriptions:manage"
    COUPONS_MANAGE = "coupons:manage"

    # Business Profile, Branches & Operations (Prompt 16)
    BUSINESS_VIEW = "business:view"
    BUSINESS_CREATE = "business:create"
    BUSINESS_UPDATE = "business:update"
    BUSINESS_DELETE = "business:delete"
    BUSINESS_MANAGE = "business:manage"
    BRANCH_VIEW = "branch:view"
    BRANCH_CREATE = "branch:create"
    BRANCH_UPDATE = "branch:update"
    BRANCH_DELETE = "branch:delete"
    BRANCH_MANAGE = "branch:manage"
    CATALOGUE_VIEW = "catalogue:view"
    CATALOGUE_MANAGE = "catalogue:manage"
    BRAND_VIEW = "brand:view"
    BRAND_MANAGE = "brand:manage"
    VERIFICATION_SUBMIT = "verification:submit"
    VERIFICATION_REVIEW = "verification:review"

    # External Platform Integrations & OAuth Connections (Prompt 17)
    INTEGRATIONS_VIEW = "integrations:view"
    INTEGRATIONS_CONNECT = "integrations:connect"
    INTEGRATIONS_MANAGE = "integrations:manage"
    INTEGRATIONS_SYNC = "integrations:sync"
    WEBHOOKS_MANAGE = "webhooks:manage"
    INTEGRATIONS_PROVIDERS_MANAGE = "integrations:providers_manage"


# Scoped role permission mappings
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "OWNER": {
        Permission.ORG_VIEW.value,
        Permission.ORG_UPDATE.value,
        Permission.ORG_SUSPEND.value,
        Permission.ORG_TRANSFER_OWNERSHIP.value,
        Permission.ORG_DELETE.value,
        Permission.MEMBERS_VIEW.value,
        Permission.MEMBERS_INVITE.value,
        Permission.MEMBERS_MANAGE.value,
        Permission.MEMBERS_REMOVE.value,
        Permission.TEAMS_VIEW.value,
        Permission.TEAMS_MANAGE.value,
        Permission.AGENCY_REQUEST.value,
        Permission.AGENCY_MANAGE.value,
        Permission.AGENCY_ASSIGN.value,
        Permission.AUDIT_READ.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.BILLING_VIEW.value,
        Permission.BILLING_MANAGE.value,
        Permission.PLANS_MANAGE.value,
        Permission.SUBSCRIPTIONS_MANAGE.value,
        Permission.COUPONS_MANAGE.value,
        Permission.BUSINESS_VIEW.value,
        Permission.BUSINESS_CREATE.value,
        Permission.BUSINESS_UPDATE.value,
        Permission.BUSINESS_DELETE.value,
        Permission.BUSINESS_MANAGE.value,
        Permission.BRANCH_VIEW.value,
        Permission.BRANCH_CREATE.value,
        Permission.BRANCH_UPDATE.value,
        Permission.BRANCH_DELETE.value,
        Permission.BRANCH_MANAGE.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.CATALOGUE_MANAGE.value,
        Permission.BRAND_VIEW.value,
        Permission.BRAND_MANAGE.value,
        Permission.VERIFICATION_SUBMIT.value,
        Permission.VERIFICATION_REVIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_MANAGE.value,
        Permission.INTEGRATIONS_SYNC.value,
        Permission.WEBHOOKS_MANAGE.value,
    },
    "ADMIN": {
        Permission.ORG_VIEW.value,
        Permission.ORG_UPDATE.value,
        Permission.MEMBERS_VIEW.value,
        Permission.MEMBERS_INVITE.value,
        Permission.MEMBERS_MANAGE.value,
        Permission.TEAMS_VIEW.value,
        Permission.TEAMS_MANAGE.value,
        Permission.AGENCY_REQUEST.value,
        Permission.AGENCY_MANAGE.value,
        Permission.AGENCY_ASSIGN.value,
        Permission.AUDIT_READ.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.BILLING_VIEW.value,
        Permission.BILLING_MANAGE.value,
        Permission.PLANS_MANAGE.value,
        Permission.SUBSCRIPTIONS_MANAGE.value,
        Permission.COUPONS_MANAGE.value,
        Permission.BUSINESS_VIEW.value,
        Permission.BUSINESS_CREATE.value,
        Permission.BUSINESS_UPDATE.value,
        Permission.BUSINESS_DELETE.value,
        Permission.BUSINESS_MANAGE.value,
        Permission.BRANCH_VIEW.value,
        Permission.BRANCH_CREATE.value,
        Permission.BRANCH_UPDATE.value,
        Permission.BRANCH_DELETE.value,
        Permission.BRANCH_MANAGE.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.CATALOGUE_MANAGE.value,
        Permission.BRAND_VIEW.value,
        Permission.BRAND_MANAGE.value,
        Permission.VERIFICATION_SUBMIT.value,
        Permission.VERIFICATION_REVIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_MANAGE.value,
        Permission.INTEGRATIONS_SYNC.value,
        Permission.WEBHOOKS_MANAGE.value,
        Permission.INTEGRATIONS_PROVIDERS_MANAGE.value,
    },
    "MEMBER": {
        Permission.ORG_VIEW.value,
        Permission.MEMBERS_VIEW.value,
        Permission.TEAMS_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.BILLING_VIEW.value,
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_SYNC.value,
    },
    "COLLABORATOR": {
        Permission.ORG_VIEW.value,
        Permission.TEAMS_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
    },
    "VIEWER": {
        Permission.ORG_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.BILLING_VIEW.value,
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
    },
}


def role_has_permission(role: str, permission: str) -> bool:
    """Verifies whether an organization role grants a specific atomic permission."""
    perms = ROLE_PERMISSIONS.get(role, set())
    return permission in perms


# Business- and branch-scoped role permission matrix (Prompt 16)
BUSINESS_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "BUSINESS_OWNER": {
        Permission.BUSINESS_VIEW.value,
        Permission.BUSINESS_CREATE.value,
        Permission.BUSINESS_UPDATE.value,
        Permission.BUSINESS_DELETE.value,
        Permission.BUSINESS_MANAGE.value,
        Permission.BRANCH_VIEW.value,
        Permission.BRANCH_CREATE.value,
        Permission.BRANCH_UPDATE.value,
        Permission.BRANCH_DELETE.value,
        Permission.BRANCH_MANAGE.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.CATALOGUE_MANAGE.value,
        Permission.BRAND_VIEW.value,
        Permission.BRAND_MANAGE.value,
        Permission.VERIFICATION_SUBMIT.value,
        Permission.AUDIT_READ.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_MANAGE.value,
        Permission.INTEGRATIONS_SYNC.value,
        Permission.WEBHOOKS_MANAGE.value,
    },
    "BUSINESS_ADMIN": {
        Permission.BUSINESS_VIEW.value,
        Permission.BUSINESS_UPDATE.value,
        Permission.BUSINESS_MANAGE.value,
        Permission.BRANCH_VIEW.value,
        Permission.BRANCH_CREATE.value,
        Permission.BRANCH_UPDATE.value,
        Permission.BRANCH_DELETE.value,
        Permission.BRANCH_MANAGE.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.CATALOGUE_MANAGE.value,
        Permission.BRAND_VIEW.value,
        Permission.BRAND_MANAGE.value,
        Permission.VERIFICATION_SUBMIT.value,
        Permission.AUDIT_READ.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_MANAGE.value,
        Permission.INTEGRATIONS_SYNC.value,
        Permission.WEBHOOKS_MANAGE.value,
    },
    "BUSINESS_MANAGER": {
        Permission.BUSINESS_VIEW.value,
        Permission.BUSINESS_UPDATE.value,
        Permission.BRANCH_VIEW.value,
        Permission.BRANCH_CREATE.value,
        Permission.BRANCH_UPDATE.value,
        Permission.BRANCH_MANAGE.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.CATALOGUE_MANAGE.value,
        Permission.BRAND_VIEW.value,
        Permission.BRAND_MANAGE.value,
        Permission.VERIFICATION_SUBMIT.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_MANAGE.value,
        Permission.INTEGRATIONS_SYNC.value,
    },
    "BRANCH_MANAGER": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.BRANCH_UPDATE.value,
        Permission.BRANCH_MANAGE.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.CATALOGUE_MANAGE.value,
        Permission.BRAND_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_SYNC.value,
    },
    "MARKETING_MANAGER": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.CATALOGUE_MANAGE.value,
        Permission.BRAND_VIEW.value,
        Permission.BRAND_MANAGE.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_SYNC.value,
    },
    "CONTENT_CREATOR": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
    },
    "ANALYST": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
    },
    "VIEWER": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
    },
}


def business_role_has_permission(role: str, permission: str) -> bool:
    """Verifies whether a business/branch role grants a specific atomic permission."""
    perms = BUSINESS_ROLE_PERMISSIONS.get(role, set())
    return permission in perms


class PermissionDeniedException(BasePlatformException):
    """Raised when an authenticated user lacks the required scoped permission."""

    def __init__(self, permission: str, details: dict[str, Any] | None = None):
        super().__init__(
            message=f"Access denied: missing required permission '{permission}'.",
            code="FORBIDDEN",
            status_code=403,
            details=details or {"required_permission": permission},
        )
