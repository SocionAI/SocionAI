"""
Payment Gateway Factory & Resolver.
"""

from pydantic import SecretStr

from app.core.config import settings
from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.billing.gateways.base import PaymentGatewayPort
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.gateways.razorpay import RazorpayPaymentGatewayAdapter
from app.modules.billing.gateways.stripe import StripePaymentGatewayAdapter


def _secret_value(raw: object) -> str:
    if isinstance(raw, SecretStr):
        return raw.get_secret_value().strip()
    return str(raw or "").strip()


def get_payment_gateway(provider_name: str | None = None) -> PaymentGatewayPort:
    """
    Resolves the appropriate payment gateway adapter based on configuration or provider name.
    DEV, testing and sandbox execution always use a mock. Live Stripe/Razorpay adapters are
    returned in non-sandbox environments only when all required credentials are configured;
    otherwise selection fails closed with HTTP 503.
    """
    provider = (provider_name or getattr(settings, "DEFAULT_PAYMENT_PROVIDER", "mock")).lower()

    if provider not in {"mock", "stripe", "razorpay"}:
        raise ValidationException("The selected payment provider is not supported.")
    if settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in {
        "development",
        "testing",
        "sandbox",
    }:
        return SandboxMockPaymentGatewayAdapter()

    if provider == "stripe":
        secret_key = _secret_value(getattr(settings, "STRIPE_SECRET_KEY", ""))
        webhook_secret = _secret_value(getattr(settings, "STRIPE_WEBHOOK_SECRET", ""))
        if secret_key and webhook_secret:
            return StripePaymentGatewayAdapter(secret_key=secret_key, webhook_secret=webhook_secret)

    if provider == "razorpay":
        key_id = _secret_value(getattr(settings, "RAZORPAY_KEY_ID", ""))
        key_secret = _secret_value(getattr(settings, "RAZORPAY_KEY_SECRET", ""))
        webhook_secret = _secret_value(getattr(settings, "RAZORPAY_WEBHOOK_SECRET", ""))
        if key_id and key_secret and webhook_secret:
            return RazorpayPaymentGatewayAdapter(
                key_id=key_id,
                key_secret=key_secret,
                webhook_secret=webhook_secret,
            )

    raise BasePlatformException(
        message="Live billing is unavailable for this deployment. Please contact your administrator.",
        code="BILLING_PROVIDER_UNAVAILABLE",
        status_code=503,
    )
