"""
Phase 6: Policy-Safe Automation & Agentic Pre-Flight Compliance Gate.

Prevents account/app suspension across Google Business Profile, Meta (FB/IG),
YouTube, WhatsApp Business, LinkedIn, X, and TikTok during dev, testing, and live runs.
"""

from dataclasses import dataclass

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException


@dataclass(frozen=True)
class PolicyCheckInput:
    provider_key: str
    action_type: str
    environment: str | None = None
    is_sandbox_adapter: bool = False
    review_rating: int | None = None
    human_approved: bool = False
    ig_posts_last_24h: int = 0
    within_24h_messaging_window: bool = True
    youtube_daily_units_used: int = 0
    youtube_daily_units_limit: int = 10000
    youtube_action_cost: int = 50
    whatsapp_has_opt_in: bool = True
    whatsapp_opted_out: bool = False
    whatsapp_template_approved: bool = True


_PROHIBITED_ACTIONS = {
    "scrape",
    "browser_automation",
    "synthetic_like",
    "synthetic_follow",
    "synthetic_view",
    "fake_review",
    "bulk_unsolicited_dm",
}


def evaluate_channel_policy(check: PolicyCheckInput) -> dict[str, object]:
    """
    Validates an outbound publishing, messaging, or agentic action against
    platform policies before dispatching to external APIs or Celery workers.
    """
    settings = get_settings()
    env = (check.environment or settings.ENVIRONMENT).lower()
    provider = check.provider_key.lower()
    action = check.action_type.lower()

    if action in _PROHIBITED_ACTIONS:
        raise BasePlatformException(
            message=f"Action '{action}' violates official API & anti-spam policies.",
            code="POLICY_PROHIBITED_ACTION",
            status_code=422,
        )

    if env in ("development", "testing", "sandbox") and not check.is_sandbox_adapter:
        raise BasePlatformException(
            message=f"Live external API calls are blocked in '{env}' environment; use SandboxMockAdapter.",
            code="POLICY_SANDBOX_REQUIRED",
            status_code=403,
        )

    if provider in ("google_business_profile", "gbp") and action == "review_reply":
        if check.review_rating is not None and check.review_rating < 3 and not check.human_approved:
            raise BasePlatformException(
                message="GBP review replies under 3 stars require explicit human approval.",
                code="POLICY_APPROVAL_REQUIRED",
                status_code=422,
            )

    if provider in ("instagram", "meta") and action in ("publish_post", "ig_publish"):
        if check.ig_posts_last_24h >= 50:
            raise BasePlatformException(
                message="Instagram 50 posts / 24hr publishing cap reached.",
                code="POLICY_RATE_CAP_EXCEEDED",
                status_code=429,
            )

    if provider in ("facebook", "instagram", "meta") and action == "dm_reply":
        if not check.within_24h_messaging_window:
            raise BasePlatformException(
                message="Meta messaging reply blocked outside the 24-hour customer service window.",
                code="POLICY_WINDOW_EXPIRED",
                status_code=422,
            )

    if provider == "youtube":
        if (
            check.youtube_daily_units_used + check.youtube_action_cost
            > check.youtube_daily_units_limit
        ):
            raise BasePlatformException(
                message="YouTube Data API v3 daily quota budget would be exceeded.",
                code="POLICY_QUOTA_EXCEEDED",
                status_code=429,
            )

    if provider in ("whatsapp", "whatsapp_business") and action in (
        "send_template",
        "campaign_send",
    ):
        if check.whatsapp_opted_out or not check.whatsapp_has_opt_in:
            raise BasePlatformException(
                message="WhatsApp outbound messaging requires active opt-in consent and no opt-out.",
                code="POLICY_CONSENT_REQUIRED",
                status_code=422,
            )
        if not check.whatsapp_template_approved:
            raise BasePlatformException(
                message="WhatsApp outbound template must be pre-approved by Meta.",
                code="POLICY_TEMPLATE_UNAPPROVED",
                status_code=422,
            )

    return {
        "allowed": True,
        "provider_key": provider,
        "action_type": action,
        "environment": env,
    }
