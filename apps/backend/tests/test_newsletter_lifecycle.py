from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.modules.cms import newsletter_router, newsletter_service
from app.modules.cms.newsletter_schemas import NewsletterSubscribeInput


def test_newsletter_unsubscribe_token_hash_is_not_plaintext() -> None:
    token = "a" * 64
    hashed = newsletter_service._token_hash(token)

    assert hashed != token
    assert len(hashed) == 64


@pytest.mark.asyncio
async def test_newsletter_rejects_missing_consent_without_database_access() -> None:
    db = SimpleNamespace(execute=AsyncMock())

    result = await newsletter_service.subscribe(
        db,
        NewsletterSubscribeInput(
            email="person@example.com",
            consent=False,
            portal_scope="customer",
        ),
    )

    assert result.status == "consent_required"
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_newsletter_subscription_scopes_record_and_sends_fragment_unsubscribe_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None)),
        add=Mock(),
        flush=AsyncMock(),
    )
    send_email = AsyncMock(return_value=SimpleNamespace(status="SENT"))
    monkeypatch.setattr(newsletter_service.EmailService, "send_email", send_email)
    monkeypatch.setattr(
        newsletter_service,
        "get_settings",
        lambda: SimpleNamespace(
            NEXT_PUBLIC_CUSTOMER_URL="https://customer.example",
            NEXT_PUBLIC_PARTNER_URL="https://partner.example",
            NEXT_PUBLIC_ADMIN_URL="https://admin.example",
        ),
    )

    result = await newsletter_service.subscribe(
        db,
        NewsletterSubscribeInput(
            email="person@example.com",
            consent=True,
            portal_scope="partner",
        ),
    )

    subscriber = db.add.call_args.args[0]
    assert result.status == "accepted"
    assert subscriber.portal_scope == "partner"
    assert subscriber.subscribed is True
    assert len(subscriber.unsubscribe_token_hash) == 64
    assert "https://partner.example/newsletter/unsubscribe#token=" in send_email.call_args.args[1].text_body
    assert subscriber.unsubscribe_token_hash not in send_email.call_args.args[1].text_body


@pytest.mark.asyncio
async def test_duplicate_newsletter_subscription_does_not_rotate_token_or_send_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    subscriber = SimpleNamespace(
        subscribed=True,
        unsubscribe_token_hash="a" * 64,
    )
    db = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=lambda: subscriber)
        ),
        flush=AsyncMock(),
    )
    send_email = AsyncMock()
    monkeypatch.setattr(newsletter_service.EmailService, "send_email", send_email)

    result = await newsletter_service.subscribe(
        db,
        NewsletterSubscribeInput(
            email="person@example.com",
            consent=True,
            portal_scope="customer",
        ),
    )

    assert result.status == "accepted"
    assert subscriber.unsubscribe_token_hash == "a" * 64
    send_email.assert_not_awaited()
    db.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_newsletter_unsubscribe_is_one_use_and_clears_token() -> None:
    token = "a" * 64
    subscriber = SimpleNamespace(
        subscribed=True,
        unsubscribed_at=None,
        unsubscribe_token_hash=newsletter_service._token_hash(token),
    )
    db = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=lambda: subscriber)
        ),
        flush=AsyncMock(),
    )

    result = await newsletter_service.unsubscribe(db, token, "customer")

    assert result.unsubscribed is True
    assert subscriber.subscribed is False
    assert subscriber.unsubscribe_token_hash is None
    db.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_newsletter_surfaces_unsubscribe_delivery_failure_for_request_rollback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None)),
        add=Mock(),
        flush=AsyncMock(),
    )
    monkeypatch.setattr(
        newsletter_service.EmailService,
        "send_email",
        AsyncMock(return_value=SimpleNamespace(status="FAILED")),
    )
    monkeypatch.setattr(
        newsletter_service,
        "get_settings",
        lambda: SimpleNamespace(
            NEXT_PUBLIC_CUSTOMER_URL="https://customer.example",
            NEXT_PUBLIC_PARTNER_URL="https://partner.example",
            NEXT_PUBLIC_ADMIN_URL="https://admin.example",
        ),
    )

    with pytest.raises(newsletter_service.NewsletterDeliveryError):
        await newsletter_service.subscribe(
            db,
            NewsletterSubscribeInput(
                email="person@example.com",
                consent=True,
                portal_scope="admin",
            ),
        )


@pytest.mark.asyncio
async def test_newsletter_route_rolls_back_when_delivery_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = SimpleNamespace(rollback=AsyncMock())
    monkeypatch.setattr(
        newsletter_router.newsletter_service,
        "subscribe",
        AsyncMock(side_effect=newsletter_service.NewsletterDeliveryError()),
    )
    payload = NewsletterSubscribeInput(
        email="person@example.com",
        consent=True,
        portal_scope="customer",
    )

    with pytest.raises(newsletter_router.HTTPException) as err:
        await newsletter_router.subscribe_newsletter(payload, db)

    assert err.value.status_code == 503
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_admin_unsubscribe_marks_inactive_and_clears_token() -> None:
    subscriber = SimpleNamespace(
        subscribed=True,
        unsubscribed_at=None,
        unsubscribe_token_hash="b" * 64,
    )
    db = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=lambda: subscriber)
        ),
        flush=AsyncMock(),
    )

    result = await newsletter_service.admin_unsubscribe_subscriber(
        db, portal_scope="partner", email="User@Example.com"
    )

    assert result.affected is True
    assert result.action == "unsubscribed"
    assert result.email == "user@example.com"
    assert subscriber.subscribed is False
    assert subscriber.unsubscribe_token_hash is None
    assert subscriber.unsubscribed_at is not None
    db.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_admin_delete_subscriber_returns_affected_flag() -> None:
    db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(rowcount=1)),
        flush=AsyncMock(),
    )

    result = await newsletter_service.admin_delete_subscriber(
        db, portal_scope="customer", email="Erase@Example.com"
    )

    assert result.affected is True
    assert result.action == "deleted"
    assert result.email == "erase@example.com"
    db.flush.assert_awaited_once()


def test_csv_cell_neutralizes_formula_injection() -> None:
    assert newsletter_service._neutralize_csv_cell("=cmd|' /C calc'!A0").startswith("'")
    assert newsletter_service._neutralize_csv_cell("+SUM(A1)").startswith("'")
    assert newsletter_service._neutralize_csv_cell("normal@example.com") == "normal@example.com"


def test_branding_footer_validation_rejects_unsafe_urls() -> None:
    from app.modules.branding.schemas import BrandConfigUpdateDTO

    with pytest.raises(ValueError, match="http"):
        BrandConfigUpdateDTO(
            navigation_schema={
                "footer": {
                    "customer": {
                        "social_links": [
                            {"label": "Bad", "href": "javascript:alert(1)", "icon": "x"}
                        ]
                    }
                }
            }
        )

    with pytest.raises(ValueError, match="Unsupported footer portal key"):
        BrandConfigUpdateDTO(
            navigation_schema={"footer": {"unknown_portal": {}}}
        )

    valid = BrandConfigUpdateDTO(
        navigation_schema={
            "footer": {
                "customer": {
                    "groups": [
                        {
                            "title": "Product",
                            "icon": "sparkles",
                            "links": [{"label": "Features", "href": "/features"}],
                        }
                    ],
                    "social_links": [
                        {
                            "label": "LinkedIn",
                            "href": "https://www.linkedin.com/company/socionai",
                            "icon": "linkedin",
                            "enabled": True,
                            "order": 1,
                        }
                    ],
                    "contact": {"email": "support@socionai.example.com"},
                    "newsletter": {"enabled": True, "title": "Updates"},
                }
            }
        }
    )
    assert valid.navigation_schema["footer"]["customer"]["groups"][0]["title"] == "Product"


@pytest.mark.asyncio
async def test_newsletter_unsubscribe_rejects_expired_token() -> None:
    from datetime import datetime, timedelta, timezone

    token = "e" * 64
    subscriber = SimpleNamespace(
        subscribed=True,
        unsubscribed_at=None,
        unsubscribe_token_hash=newsletter_service._token_hash(token),
        unsubscribe_token_expires_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    db = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=lambda: subscriber)
        ),
        flush=AsyncMock(),
    )

    result = await newsletter_service.unsubscribe(db, token, "customer")

    assert result.unsubscribed is False
    assert result.reason == "expired"
    assert subscriber.subscribed is True
    db.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_newsletter_unsubscribe_reports_invalid_or_used_token() -> None:
    db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None)),
        flush=AsyncMock(),
    )

    result = await newsletter_service.unsubscribe(db, "z" * 64, "admin")

    assert result.unsubscribed is False
    assert result.reason == "invalid_or_used"
    db.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_newsletter_subscribe_sets_30_day_token_expiry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import datetime, timedelta, timezone

    db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None)),
        add=Mock(),
        flush=AsyncMock(),
    )
    monkeypatch.setattr(
        newsletter_service.EmailService,
        "send_email",
        AsyncMock(return_value=SimpleNamespace(status="SENT")),
    )
    monkeypatch.setattr(
        newsletter_service,
        "get_settings",
        lambda: SimpleNamespace(
            NEXT_PUBLIC_CUSTOMER_URL="https://customer.example",
            NEXT_PUBLIC_PARTNER_URL="https://partner.example",
            NEXT_PUBLIC_ADMIN_URL="https://admin.example",
        ),
    )

    before = datetime.now(timezone.utc)
    await newsletter_service.subscribe(
        db,
        NewsletterSubscribeInput(
            email="ttl@example.com",
            consent=True,
            portal_scope="admin",
        ),
    )
    subscriber = db.add.call_args.args[0]
    assert subscriber.unsubscribe_token_expires_at is not None
    assert subscriber.unsubscribe_token_expires_at >= before + timedelta(days=29)
    assert subscriber.unsubscribe_token_expires_at <= before + timedelta(days=31)


