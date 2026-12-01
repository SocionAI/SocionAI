"""
Payment Gateway Factory & Resolver.
"""

from app.core.config import settings
from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.billing.gateways.base import PaymentGatewayPort
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter


def get_payment_gateway(provider_name: str | None = None) -> PaymentGatewayPort:
    """
    Resolves the appropriate payment gateway adapter based on configuration or provider name.
    DEV, testing and sandbox execution always use a mock. Unimplemented live
    provider execution fails closed instead of synthesizing successful payments.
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

    # The live adapters currently synthesize checkout IDs/URLs rather than calling providers.
    # Keep them unreachable from application billing until real provider execution is verified.
    raise BasePlatformException(
        message="Live billing is unavailable for this deployment. Please contact your administrator.",
        code="BILLING_PROVIDER_UNAVAILABLE",
        status_code=503,
    )
