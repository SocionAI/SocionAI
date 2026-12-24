"""
Test Suite: Phase 6 Policy-Safe Automation & Agentic Pre-Flight Compliance Gate.
"""

import pytest

from app.core.exceptions import BasePlatformException
from app.modules.integrations.policy_guard import PolicyCheckInput, evaluate_channel_policy


def test_prohibited_actions_are_blocked() -> None:
    for action in ("scrape", "fake_review", "synthetic_like", "bulk_unsolicited_dm"):
        with pytest.raises(BasePlatformException) as exc:
            evaluate_channel_policy(
                PolicyCheckInput(
                    provider_key="meta",
                    action_type=action,
                    environment="production",
                )
            )
        assert exc.value.code == "POLICY_PROHIBITED_ACTION"


def test_sandbox_isolation_blocks_live_calls_in_dev_and_test() -> None:
    with pytest.raises(BasePlatformException) as exc:
        evaluate_channel_policy(
            PolicyCheckInput(
                provider_key="google_business_profile",
                action_type="publish_post",
                environment="testing",
                is_sandbox_adapter=False,
            )
        )
    assert exc.value.code == "POLICY_SANDBOX_REQUIRED"

    res = evaluate_channel_policy(
        PolicyCheckInput(
            provider_key="google_business_profile",
            action_type="publish_post",
            environment="testing",
            is_sandbox_adapter=True,
        )
    )
    assert res["allowed"] is True


def test_gbp_low_star_review_requires_human_approval() -> None:
    with pytest.raises(BasePlatformException) as exc:
        evaluate_channel_policy(
            PolicyCheckInput(
                provider_key="google_business_profile",
                action_type="review_reply",
                environment="production",
                review_rating=2,
                human_approved=False,
            )
        )
    assert exc.value.code == "POLICY_APPROVAL_REQUIRED"

    ok = evaluate_channel_policy(
        PolicyCheckInput(
            provider_key="google_business_profile",
            action_type="review_reply",
            environment="production",
            review_rating=2,
            human_approved=True,
        )
    )
    assert ok["allowed"] is True


def test_meta_ig_cap_and_dm_window() -> None:
    with pytest.raises(BasePlatformException) as exc:
        evaluate_channel_policy(
            PolicyCheckInput(
                provider_key="instagram",
                action_type="publish_post",
                environment="production",
                ig_posts_last_24h=50,
            )
        )
    assert exc.value.code == "POLICY_RATE_CAP_EXCEEDED"

    with pytest.raises(BasePlatformException) as exc2:
        evaluate_channel_policy(
            PolicyCheckInput(
                provider_key="facebook",
                action_type="dm_reply",
                environment="production",
                within_24h_messaging_window=False,
            )
        )
    assert exc2.value.code == "POLICY_WINDOW_EXPIRED"


def test_youtube_quota_and_whatsapp_consent_guards() -> None:
    with pytest.raises(BasePlatformException) as yt_exc:
        evaluate_channel_policy(
            PolicyCheckInput(
                provider_key="youtube",
                action_type="upload_video",
                environment="production",
                youtube_daily_units_used=9960,
                youtube_daily_units_limit=10000,
                youtube_action_cost=50,
            )
        )
    assert yt_exc.value.code == "POLICY_QUOTA_EXCEEDED"

    with pytest.raises(BasePlatformException) as wa_exc:
        evaluate_channel_policy(
            PolicyCheckInput(
                provider_key="whatsapp_business",
                action_type="send_template",
                environment="production",
                whatsapp_has_opt_in=False,
            )
        )
    assert wa_exc.value.code == "POLICY_CONSENT_REQUIRED"

    with pytest.raises(BasePlatformException) as wa_tpl:
        evaluate_channel_policy(
            PolicyCheckInput(
                provider_key="whatsapp_business",
                action_type="send_template",
                environment="production",
                whatsapp_has_opt_in=True,
                whatsapp_template_approved=False,
            )
        )
    assert wa_tpl.value.code == "POLICY_TEMPLATE_UNAPPROVED"
