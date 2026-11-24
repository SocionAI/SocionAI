"""
Payment Gateway Factory & Resolver.
"""

from app.core.config import settings
from app.modules.billing.gateways.base import PaymentGatewayPort
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.gateways.razorpay import RazorpayPaymentGatewayAdapter
from app.modules.billing.gateways.stripe import StripePaymentGatewayAdapter


def get_payment_gateway(provider_name: str | None = None) -> PaymentGatewayPort:
    """
    Resolves the appropriate payment gateway adapter based on configuration or provider name.
    In testing, sandbox, or development with mock credentials, defaults to SandboxMockPaymentGatewayAdapter.
    """
    provider = (provider_name or getattr(settings, "DEFAULT_PAYMENT_PROVIDER", "mock")).lower()

    if settings.ENVIRONMENT in ["testing", "sandbox"] or provider == "mock":
        return SandboxMockPaymentGatewayAdapter()

    if provider == "stripe":
        stripe_secret = getattr(settings, "STRIPE_SECRET_KEY", "sk_test_mock")
        webhook_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock")
        return StripePaymentGatewayAdapter(secret_key=stripe_secret, webhook_secret=webhook_secret)

    if provider == "razorpay":
        rzp_key = getattr(settings, "RAZORPAY_KEY_ID", "rzp_test_mock")
        rzp_secret = getattr(settings, "RAZORPAY_KEY_SECRET", "rzp_secret_mock")
        webhook_secret = getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "rzp_whsec_mock")
        return RazorpayPaymentGatewayAdapter(
            key_id=rzp_key, key_secret=rzp_secret, webhook_secret=webhook_secret
        )

    return SandboxMockPaymentGatewayAdapter()
