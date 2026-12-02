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
    POSTS_SCHEDULE = "posts:schedule"
    POSTS_CANCEL = "posts:cancel"
    POSTS_RETRY = "posts:retry"
    PUBLISHING_QUEUE_MANAGE = "publishing:queue_manage"
    PUBLISHING_HISTORY_READ = "publishing:history_read"
    NOTIFICATIONS_VIEW = "notifications:view"
    NOTIFICATIONS_MANAGE = "notifications:manage"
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

    # WhatsApp Business Platform (Prompt 24)
    WHATSAPP_VIEW = "whatsapp:view"
    WHATSAPP_MESSAGES_SEND = "whatsapp:messages_send"
    WHATSAPP_TEMPLATES_MANAGE = "whatsapp:templates_manage"
    WHATSAPP_CAMPAIGNS_MANAGE = "whatsapp:campaigns_manage"
    WHATSAPP_CONTACTS_MANAGE = "whatsapp:contacts_manage"

    # Google Ads API Integration (Prompt 25)
    GOOGLE_ADS_VIEW = "google_ads:view"
    GOOGLE_ADS_CAMPAIGNS_MANAGE = "google_ads:campaigns_manage"
    GOOGLE_ADS_BUDGETS_APPROVE = "google_ads:budgets_approve"
    GOOGLE_ADS_ADS_MANAGE = "google_ads:ads_manage"
    GOOGLE_ADS_REPORTS_READ = "google_ads:reports_read"

    # Google Analytics 4 (GA4) Integration (Prompt 26)
    GOOGLE_ANALYTICS_VIEW = "google_analytics:view"
    GOOGLE_ANALYTICS_REPORTS_RUN = "google_analytics:reports_run"
    GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE = "google_analytics:custom_reports_manage"
    GOOGLE_ANALYTICS_ADMIN_READ = "google_analytics:admin_read"
    GOOGLE_ANALYTICS_EXPORTS_READ = "google_analytics:exports_read"

    # AI Content Generation & Creative Studio (Prompt 27)
    AI_VIEW = "ai:view"
    AI_GENERATE_COPY = "ai:generate_copy"
    AI_GENERATE_MEDIA = "ai:generate_media"
    AI_LIBRARY_MANAGE = "ai:library_manage"
    AI_PROMPTS_MANAGE = "ai:prompts_manage"
    AI_PROVIDERS_MANAGE = "ai:providers_manage"

    # Content Approval Workflows & Team Collaboration (Prompt 29)
    APPROVALS_WORKFLOWS_VIEW = "approvals:workflows_view"
    APPROVALS_WORKFLOWS_MANAGE = "approvals:workflows_manage"
    APPROVALS_SUBMIT = "approvals:submit"
    APPROVALS_REVIEW = "approvals:review"
    APPROVALS_DELEGATE = "approvals:delegate"
    APPROVALS_REASSIGN = "approvals:reassign"
    APPROVALS_BULK_APPROVE = "approvals:bulk_approve"
    APPROVALS_WITHDRAW = "approvals:withdraw"
    APPROVALS_COMMENTS_MANAGE = "approvals:comments_manage"
    APPROVALS_AUDIT_READ = "approvals:audit_read"

    # Unified Social Inbox & Customer Engagement Management (Prompt 30)
    INBOX_VIEW = "inbox:view"
    INBOX_REPLY = "inbox:reply"
    INBOX_ASSIGN = "inbox:assign"
    INBOX_NOTES_MANAGE = "inbox:notes_manage"
    INBOX_LABELS_MANAGE = "inbox:labels_manage"
    INBOX_SLA_MANAGE = "inbox:sla_manage"
    INBOX_AI_ASSIST = "inbox:ai_assist"
    INBOX_CONTACTS_MANAGE = "inbox:contacts_manage"
    INBOX_AUDIT_READ = "inbox:audit_read"

    # Platform Support & Diagnostics (Prompt 31)
    SUPPORT_VIEW = "support:view"
    SUPPORT_MANAGE = "support:manage"

    AUTOMATION_VIEW = "automation:view"
    AUTOMATION_MANAGE = "automation:manage"
    AUTOMATION_EXECUTE = "automation:execute"

    # Campaign Management & Orchestration (Prompt 32)
    CAMPAIGNS_VIEW = "campaigns:view"
    CAMPAIGNS_MANAGE = "campaigns:manage"
    CAMPAIGNS_APPROVE = "campaigns:approve"
    CAMPAIGNS_PUBLISH = "campaigns:publish"
    CAMPAIGNS_BUDGET_MANAGE = "campaigns:budget_manage"
    CAMPAIGNS_ANALYTICS_VIEW = "campaigns:analytics_view"
    CAMPAIGNS_EXPORT = "campaigns:export"

    # Consolidated Analytics, BI & Enterprise Reporting (Prompt 34)
    ANALYTICS_ADS_VIEW = "analytics:ads_view"
    ANALYTICS_FINANCIAL_VIEW = "analytics:financial_view"
    ANALYTICS_AGENCY_PORTFOLIO_VIEW = "analytics:agency_portfolio_view"
    REPORTS_CREATE = "reports:create"
    REPORTS_EDIT = "reports:edit"
    REPORTS_EXPORT = "reports:export"
    REPORTS_SCHEDULE = "reports:schedule"
    REPORTS_RECIPIENTS_MANAGE = "reports:recipients_manage"


class PlatformAdminRole(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    RELEASE_MANAGER = "RELEASE_MANAGER"
    QA_APPROVER = "QA_APPROVER"
    PROD_APPROVER = "PROD_APPROVER"
    OPS_ADMIN = "OPS_ADMIN"
    SUPPORT_ADMIN = "SUPPORT_ADMIN"


class PlatformPermission(str, Enum):
    ENV_READ = "platform:env_read"
    ENV_MANAGE = "platform:env_manage"
    RELEASE_CREATE = "platform:release_create"
    RELEASE_PROMOTE = "platform:release_promote"
    RELEASE_APPROVE_QA = "platform:release_approve_qa"
    RELEASE_APPROVE_PROD = "platform:release_approve_prod"
    DEPLOY_EXECUTE = "platform:deploy_execute"
    ROLLBACK_EXECUTE = "platform:rollback_execute"
    TESTS_READ = "platform:tests_read"
    TESTS_RUN = "platform:tests_run"
    BACKUPS_READ = "platform:backups_read"
    BACKUPS_MANAGE = "platform:backups_manage"
    MONITORING_READ = "platform:monitoring_read"
    MONITORING_MANAGE = "platform:monitoring_manage"
    AI_ADMIN_MANAGE = "platform:ai_admin_manage"
    USERS_READ = "platform:users_read"
    USERS_MANAGE = "platform:users_manage"
    SUPPORT_READ = "platform:support_read"
    SUPPORT_MANAGE = "platform:support_manage"
    FLAGS_MANAGE = "platform:flags_manage"
    AUDIT_READ = "platform:audit_read"
    ANALYTICS_PLATFORM_VIEW = "platform:analytics_view"


PLATFORM_ROLE_PERMISSIONS: dict[str, set[str]] = {
    PlatformAdminRole.SUPER_ADMIN.value: {p.value for p in PlatformPermission},
    PlatformAdminRole.RELEASE_MANAGER.value: {
        PlatformPermission.ENV_READ.value,
        PlatformPermission.RELEASE_CREATE.value,
        PlatformPermission.RELEASE_PROMOTE.value,
        PlatformPermission.DEPLOY_EXECUTE.value,
        PlatformPermission.ROLLBACK_EXECUTE.value,
        PlatformPermission.TESTS_READ.value,
        PlatformPermission.TESTS_RUN.value,
        PlatformPermission.BACKUPS_READ.value,
        PlatformPermission.MONITORING_READ.value,
        PlatformPermission.AUDIT_READ.value,
    },
    PlatformAdminRole.QA_APPROVER.value: {
        PlatformPermission.ENV_READ.value,
        PlatformPermission.RELEASE_APPROVE_QA.value,
        PlatformPermission.TESTS_READ.value,
        PlatformPermission.TESTS_RUN.value,
        PlatformPermission.MONITORING_READ.value,
        PlatformPermission.AUDIT_READ.value,
    },
    PlatformAdminRole.PROD_APPROVER.value: {
        PlatformPermission.ENV_READ.value,
        PlatformPermission.RELEASE_APPROVE_PROD.value,
        PlatformPermission.DEPLOY_EXECUTE.value,
        PlatformPermission.ROLLBACK_EXECUTE.value,
        PlatformPermission.TESTS_READ.value,
        PlatformPermission.BACKUPS_READ.value,
        PlatformPermission.MONITORING_READ.value,
        PlatformPermission.AUDIT_READ.value,
    },
    PlatformAdminRole.OPS_ADMIN.value: {
        PlatformPermission.ENV_READ.value,
        PlatformPermission.ENV_MANAGE.value,
        PlatformPermission.DEPLOY_EXECUTE.value,
        PlatformPermission.ROLLBACK_EXECUTE.value,
        PlatformPermission.TESTS_READ.value,
        PlatformPermission.TESTS_RUN.value,
        PlatformPermission.BACKUPS_READ.value,
        PlatformPermission.BACKUPS_MANAGE.value,
        PlatformPermission.MONITORING_READ.value,
        PlatformPermission.MONITORING_MANAGE.value,
        PlatformPermission.AI_ADMIN_MANAGE.value,
        PlatformPermission.FLAGS_MANAGE.value,
        PlatformPermission.AUDIT_READ.value,
    },
    PlatformAdminRole.SUPPORT_ADMIN.value: {
        PlatformPermission.ENV_READ.value,
        PlatformPermission.MONITORING_READ.value,
        PlatformPermission.USERS_READ.value,
        PlatformPermission.SUPPORT_READ.value,
        PlatformPermission.SUPPORT_MANAGE.value,
        PlatformPermission.AUDIT_READ.value,
    },
}


def platform_role_has_permission(role: str | None, permission: str) -> bool:
    """Evaluates platform administration role permission matrix."""
    effective_role = role or PlatformAdminRole.SUPER_ADMIN.value
    return permission in PLATFORM_ROLE_PERMISSIONS.get(effective_role, set())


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
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_TEMPLATES_MANAGE.value,
        Permission.WHATSAPP_CAMPAIGNS_MANAGE.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
        Permission.GOOGLE_ADS_BUDGETS_APPROVE.value,
        Permission.GOOGLE_ADS_ADS_MANAGE.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.AI_PROVIDERS_MANAGE.value,
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_WORKFLOWS_MANAGE.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_REASSIGN.value,
        Permission.APPROVALS_BULK_APPROVE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.APPROVALS_COMMENTS_MANAGE.value,
        Permission.APPROVALS_AUDIT_READ.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_SLA_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.INBOX_AUDIT_READ.value,
        Permission.SUPPORT_VIEW.value,
        Permission.SUPPORT_MANAGE.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_APPROVE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_BUDGET_MANAGE.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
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
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_TEMPLATES_MANAGE.value,
        Permission.WHATSAPP_CAMPAIGNS_MANAGE.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
        Permission.GOOGLE_ADS_BUDGETS_APPROVE.value,
        Permission.GOOGLE_ADS_ADS_MANAGE.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.AI_PROVIDERS_MANAGE.value,
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_WORKFLOWS_MANAGE.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_REASSIGN.value,
        Permission.APPROVALS_BULK_APPROVE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.APPROVALS_COMMENTS_MANAGE.value,
        Permission.APPROVALS_AUDIT_READ.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_SLA_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.INBOX_AUDIT_READ.value,
        Permission.SUPPORT_VIEW.value,
        Permission.SUPPORT_MANAGE.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_APPROVE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_BUDGET_MANAGE.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
    },
    "MEMBER": {
        Permission.ORG_VIEW.value,
        Permission.MEMBERS_VIEW.value,
        Permission.TEAMS_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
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
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
        Permission.GOOGLE_ADS_ADS_MANAGE.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.SUPPORT_VIEW.value,
        Permission.SUPPORT_MANAGE.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
    },
    "COLLABORATOR": {
        Permission.ORG_VIEW.value,
        Permission.TEAMS_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.SUPPORT_VIEW.value,
        Permission.SUPPORT_MANAGE.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
    },
    "VIEWER": {
        Permission.ORG_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.BILLING_VIEW.value,
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.AI_VIEW.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.INBOX_VIEW.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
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
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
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
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_TEMPLATES_MANAGE.value,
        Permission.WHATSAPP_CAMPAIGNS_MANAGE.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
        Permission.GOOGLE_ADS_BUDGETS_APPROVE.value,
        Permission.GOOGLE_ADS_ADS_MANAGE.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_WORKFLOWS_MANAGE.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_REASSIGN.value,
        Permission.APPROVALS_BULK_APPROVE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.APPROVALS_COMMENTS_MANAGE.value,
        Permission.APPROVALS_AUDIT_READ.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_SLA_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.INBOX_AUDIT_READ.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_APPROVE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_BUDGET_MANAGE.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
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
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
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
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_TEMPLATES_MANAGE.value,
        Permission.WHATSAPP_CAMPAIGNS_MANAGE.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
        Permission.GOOGLE_ADS_BUDGETS_APPROVE.value,
        Permission.GOOGLE_ADS_ADS_MANAGE.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_WORKFLOWS_MANAGE.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_REASSIGN.value,
        Permission.APPROVALS_BULK_APPROVE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.APPROVALS_COMMENTS_MANAGE.value,
        Permission.APPROVALS_AUDIT_READ.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_SLA_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.INBOX_AUDIT_READ.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_APPROVE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_BUDGET_MANAGE.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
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
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_MANAGE.value,
        Permission.INTEGRATIONS_SYNC.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_TEMPLATES_MANAGE.value,
        Permission.WHATSAPP_CAMPAIGNS_MANAGE.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
        Permission.GOOGLE_ADS_BUDGETS_APPROVE.value,
        Permission.GOOGLE_ADS_ADS_MANAGE.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_REASSIGN.value,
        Permission.APPROVALS_BULK_APPROVE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.APPROVALS_COMMENTS_MANAGE.value,
        Permission.APPROVALS_AUDIT_READ.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_APPROVE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_BUDGET_MANAGE.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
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
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_SYNC.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.APPROVALS_COMMENTS_MANAGE.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_APPROVE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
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
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_CANCEL.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_QUEUE_MANAGE.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.NOTIFICATIONS_MANAGE.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.REVIEWS_REPLY.value,
        Permission.COMMENTS_VIEW.value,
        Permission.COMMENTS_MODERATE.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.INTEGRATIONS_CONNECT.value,
        Permission.INTEGRATIONS_SYNC.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.WHATSAPP_MESSAGES_SEND.value,
        Permission.WHATSAPP_TEMPLATES_MANAGE.value,
        Permission.WHATSAPP_CAMPAIGNS_MANAGE.value,
        Permission.WHATSAPP_CONTACTS_MANAGE.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
        Permission.GOOGLE_ADS_ADS_MANAGE.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.AI_PROMPTS_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_REVIEW.value,
        Permission.APPROVALS_DELEGATE.value,
        Permission.APPROVALS_REASSIGN.value,
        Permission.APPROVALS_BULK_APPROVE.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.APPROVALS_COMMENTS_MANAGE.value,
        Permission.APPROVALS_AUDIT_READ.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_REPLY.value,
        Permission.INBOX_ASSIGN.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_LABELS_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.INBOX_CONTACTS_MANAGE.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
        Permission.CAMPAIGNS_APPROVE.value,
        Permission.CAMPAIGNS_PUBLISH.value,
        Permission.CAMPAIGNS_BUDGET_MANAGE.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
    },
    "CONTENT_CREATOR": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.POSTS_PUBLISH.value,
        Permission.POSTS_SCHEDULE.value,
        Permission.POSTS_RETRY.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.AI_VIEW.value,
        Permission.AI_GENERATE_COPY.value,
        Permission.AI_GENERATE_MEDIA.value,
        Permission.AI_LIBRARY_MANAGE.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_SUBMIT.value,
        Permission.APPROVALS_WITHDRAW.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_NOTES_MANAGE.value,
        Permission.INBOX_AI_ASSIST.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_MANAGE.value,
    },
    "ANALYST": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.ANALYTICS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value,
        Permission.GOOGLE_ANALYTICS_ADMIN_READ.value,
        Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value,
        Permission.AI_VIEW.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.APPROVALS_AUDIT_READ.value,
        Permission.INBOX_VIEW.value,
        Permission.INBOX_AUDIT_READ.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        Permission.CAMPAIGNS_EXPORT.value,
    },
    "VIEWER": {
        Permission.BUSINESS_VIEW.value,
        Permission.BRANCH_VIEW.value,
        Permission.CATALOGUE_VIEW.value,
        Permission.BRAND_VIEW.value,
        Permission.POSTS_VIEW.value,
        Permission.PUBLISHING_HISTORY_READ.value,
        Permission.NOTIFICATIONS_VIEW.value,
        Permission.REVIEWS_VIEW.value,
        Permission.COMMENTS_VIEW.value,
        Permission.INTEGRATIONS_VIEW.value,
        Permission.WHATSAPP_VIEW.value,
        Permission.GOOGLE_ADS_VIEW.value,
        Permission.GOOGLE_ADS_REPORTS_READ.value,
        Permission.GOOGLE_ANALYTICS_VIEW.value,
        Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value,
        Permission.AI_VIEW.value,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        Permission.INBOX_VIEW.value,
        Permission.CAMPAIGNS_VIEW.value,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
    },
}


# Automation follows existing campaign visibility/management for each established role.
# Every action still checks its own atomic permission and current business scope.
for _permission_matrix in (ROLE_PERMISSIONS, BUSINESS_ROLE_PERMISSIONS):
    for _role_permissions in _permission_matrix.values():
        if Permission.CAMPAIGNS_VIEW.value in _role_permissions:
            _role_permissions.add(Permission.AUTOMATION_VIEW.value)
        if Permission.CAMPAIGNS_MANAGE.value in _role_permissions:
            _role_permissions.update(
                {Permission.AUTOMATION_MANAGE.value, Permission.AUTOMATION_EXECUTE.value}
            )

# Prompt 34 Consolidated Analytics & Reporting granular role mapping
for _role_name in ("OWNER", "ADMIN"):
    ROLE_PERMISSIONS[_role_name].update(
        {
            Permission.ANALYTICS_VIEW.value,
            Permission.ANALYTICS_ADS_VIEW.value,
            Permission.ANALYTICS_FINANCIAL_VIEW.value,
            Permission.ANALYTICS_AGENCY_PORTFOLIO_VIEW.value,
            Permission.REPORTS_CREATE.value,
            Permission.REPORTS_EDIT.value,
            Permission.REPORTS_EXPORT.value,
            Permission.REPORTS_SCHEDULE.value,
            Permission.REPORTS_RECIPIENTS_MANAGE.value,
        }
    )

ROLE_PERMISSIONS["MEMBER"].update(
    {
        Permission.ANALYTICS_ADS_VIEW.value,
        Permission.REPORTS_CREATE.value,
        Permission.REPORTS_EDIT.value,
        Permission.REPORTS_EXPORT.value,
    }
)
ROLE_PERMISSIONS["COLLABORATOR"].update(
    {
        Permission.ANALYTICS_VIEW.value,
        Permission.REPORTS_CREATE.value,
    }
)

for _biz_role in ("BUSINESS_OWNER", "BUSINESS_MANAGER", "MARKETING_MANAGER"):
    BUSINESS_ROLE_PERMISSIONS[_biz_role].update(
        {
            Permission.ANALYTICS_ADS_VIEW.value,
            Permission.ANALYTICS_FINANCIAL_VIEW.value,
            Permission.ANALYTICS_AGENCY_PORTFOLIO_VIEW.value,
            Permission.REPORTS_CREATE.value,
            Permission.REPORTS_EDIT.value,
            Permission.REPORTS_EXPORT.value,
            Permission.REPORTS_SCHEDULE.value,
            Permission.REPORTS_RECIPIENTS_MANAGE.value,
        }
    )

BUSINESS_ROLE_PERMISSIONS["BRANCH_MANAGER"].update(
    {
        Permission.ANALYTICS_ADS_VIEW.value,
        Permission.REPORTS_CREATE.value,
        Permission.REPORTS_EDIT.value,
        Permission.REPORTS_EXPORT.value,
    }
)
BUSINESS_ROLE_PERMISSIONS["ANALYST"].update(
    {
        Permission.ANALYTICS_ADS_VIEW.value,
        Permission.ANALYTICS_FINANCIAL_VIEW.value,
        Permission.REPORTS_CREATE.value,
        Permission.REPORTS_EDIT.value,
        Permission.REPORTS_EXPORT.value,
        Permission.REPORTS_SCHEDULE.value,
    }
)
BUSINESS_ROLE_PERMISSIONS["CONTENT_CREATOR"].update(
    {
        Permission.ANALYTICS_VIEW.value,
        Permission.REPORTS_CREATE.value,
    }
)

for _plat_role in (
    PlatformAdminRole.RELEASE_MANAGER.value,
    PlatformAdminRole.OPS_ADMIN.value,
    PlatformAdminRole.SUPPORT_ADMIN.value,
):
    PLATFORM_ROLE_PERMISSIONS[_plat_role].add(PlatformPermission.ANALYTICS_PLATFORM_VIEW.value)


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
