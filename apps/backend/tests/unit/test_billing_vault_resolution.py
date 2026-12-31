"""Unit tests for billing gateway resolution via Admin AES-256-GCM service vault."""

from unittest.mock import AsyncMock, patch

import pytest

from app.core.exceptions import BasePlatformException
from app.modules.billing.gateways.factory import resolve_payment_gateway
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.gateways.razorpay import RazorpayPaymentGatewayAdapter
from app.modules.billing.gateways.stripe import StripePaymentGatewayAdapter


@pytest.mark.asyncio
async def test_resolve_payment_gateway_uses_sandbox_in_dev() -> None:
    db = AsyncMock()
    with patch("app.modules.billing.gateways.factory.settings") as mock_settings:
        mock_settings.ENABLE_SANDBOX_MODE = True
        mock_settings.ENVIRONMENT = "development"
        mock_settings.DEFAULT_PAYMENT_PROVIDER = "stripe"
        gateway = await resolve_payment_gateway(db, "stripe")
    assert isinstance(gateway, SandboxMockPaymentGatewayAdapter)


@pytest.mark.asyncio
async def test_resolve_payment_gateway_falls_back_to_stripe_admin_vault() -> None:
    db = AsyncMock()
    with (
        patch("app.modules.billing.gateways.factory.settings") as mock_settings,
        patch(
            "app.modules.integrations.setup_service.get_billing_service_credentials",
            new=AsyncMock(
                return_value={
                    "secret_key": "sk_test_vault",
                    "webhook_secret": "whsec_vault",
                    "publishable_key": "pk_test_vault",
                }
            ),
        ),
    ):
        mock_settings.ENABLE_SANDBOX_MODE = False
        mock_settings.ENVIRONMENT = "production"
        mock_settings.DEFAULT_PAYMENT_PROVIDER = "stripe"
        mock_settings.STRIPE_SECRET_KEY = ""
        mock_settings.STRIPE_WEBHOOK_SECRET = ""
        gateway = await resolve_payment_gateway(db, "stripe")
    assert isinstance(gateway, StripePaymentGatewayAdapter)
    assert gateway.secret_key == "sk_test_vault"
    assert gateway.webhook_secret == "whsec_vault"


@pytest.mark.asyncio
async def test_resolve_payment_gateway_falls_back_to_razorpay_admin_vault() -> None:
    db = AsyncMock()
    with (
        patch("app.modules.billing.gateways.factory.settings") as mock_settings,
        patch(
            "app.modules.integrations.setup_service.get_billing_service_credentials",
            new=AsyncMock(
                return_value={
                    "key_id": "rzp_test_vault",
                    "key_secret": "rzp_secret_vault",
                    "webhook_secret": "rzp_whsec_vault",
                }
            ),
        ),
    ):
        mock_settings.ENABLE_SANDBOX_MODE = False
        mock_settings.ENVIRONMENT = "production"
        mock_settings.DEFAULT_PAYMENT_PROVIDER = "razorpay"
        mock_settings.RAZORPAY_KEY_ID = ""
        mock_settings.RAZORPAY_KEY_SECRET = ""
        mock_settings.RAZORPAY_WEBHOOK_SECRET = ""
        gateway = await resolve_payment_gateway(db, "razorpay")
    assert isinstance(gateway, RazorpayPaymentGatewayAdapter)


@pytest.mark.asyncio
async def test_resolve_payment_gateway_fails_closed_when_vault_empty() -> None:
    db = AsyncMock()
    with (
        patch("app.modules.billing.gateways.factory.settings") as mock_settings,
        patch(
            "app.modules.integrations.setup_service.get_billing_service_credentials",
            new=AsyncMock(return_value={}),
        ),
    ):
        mock_settings.ENABLE_SANDBOX_MODE = False
        mock_settings.ENVIRONMENT = "production"
        mock_settings.DEFAULT_PAYMENT_PROVIDER = "stripe"
        mock_settings.STRIPE_SECRET_KEY = ""
        mock_settings.STRIPE_WEBHOOK_SECRET = ""
        with pytest.raises(BasePlatformException) as exc_info:
            await resolve_payment_gateway(db, "stripe")
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "BILLING_PROVIDER_UNAVAILABLE"
