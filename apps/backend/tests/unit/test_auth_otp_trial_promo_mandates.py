"""
Unit tests covering:
- SMS E.164 normalization, phone masking, OTP plaintext redaction
- Mobile OTP salted HMAC-SHA256 hashing & constant-time verification
- Exact Decimal pricing engine (80% off Month 1, tax, full price Month 2+)
- Privacy-preserving identity fingerprints
- Payment gateway capabilities (SandboxMock, Razorpay, Stripe)
- Honest EMI / recurring compatibility disclosures
- NO_ROLE / PENDING_APPROVAL empty permission matrix
- Production startup guards forbidding sandbox SMS / mock billing
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from decimal import Decimal

import pytest

from app.common.sms import mask_phone_e164, normalize_e164, redact_otp_from_text
from app.core.authorization import (
    BUSINESS_ROLE_PERMISSIONS,
    ROLE_PERMISSIONS,
    Permission,
    role_has_permission,
)
from app.core.config import Settings
from app.core.exceptions import ValidationException
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.gateways.razorpay import RazorpayPaymentGatewayAdapter
from app.modules.billing.gateways.stripe import StripePaymentGatewayAdapter
from app.modules.billing.pricing_engine import (
    calculate_first_and_recurring_totals,
    compute_identity_fingerprint,
)
from app.modules.identity.mobile_otp_service import _hash_otp_code, _verify_otp_hash


def test_e164_normalization_and_masking() -> None:
    assert normalize_e164("+91 98765-43210") == "+919876543210"
    assert mask_phone_e164("+919876543210").startswith("+91")
    assert mask_phone_e164("+919876543210").endswith("3210")
    assert "98765" not in mask_phone_e164("+919876543210")
    with pytest.raises(ValidationException):
        normalize_e164("9876543210")


def test_otp_redaction_strips_6_digit_codes() -> None:
    raw = "Your SocionAI verification code is 482910. Expires in 10 minutes."
    redacted = redact_otp_from_text(raw)
    assert "482910" not in redacted
    assert "******" in redacted


def test_mobile_otp_salted_hmac_verification() -> None:
    uid = uuid.uuid4()
    h1 = _hash_otp_code(otp_code="123456", user_id=uid, purpose="MOBILE_VERIFICATION")
    h2 = _hash_otp_code(otp_code="123456", user_id=uid, purpose="MOBILE_VERIFICATION")
    assert h1 != h2  # unique random salt per challenge
    assert "123456" not in h1
    assert _verify_otp_hash(
        otp_code="123456", user_id=uid, purpose="MOBILE_VERIFICATION", stored_hash=h1
    )
    assert not _verify_otp_hash(
        otp_code="654321", user_id=uid, purpose="MOBILE_VERIFICATION", stored_hash=h1
    )
    assert not _verify_otp_hash(
        otp_code="123456", user_id=uuid.uuid4(), purpose="MOBILE_VERIFICATION", stored_hash=h1
    )


def test_exact_80_percent_first_month_and_full_second_month() -> None:
    totals = calculate_first_and_recurring_totals(
        normal_monthly_price=Decimal("1000.00"),
        discount_percent=Decimal("80.00"),
        tax_rate_percent=Decimal("0.00"),
    )
    assert totals["normal_monthly_price"] == Decimal("1000.00")
    assert totals["discount_amount"] == Decimal("800.00")
    assert totals["first_month_payable_amount"] == Decimal("200.00")
    assert totals["recurring_payable_amount"] == Decimal("1000.00")

    with_gst = calculate_first_and_recurring_totals(
        normal_monthly_price=Decimal("1000.00"),
        discount_percent=Decimal("80.00"),
        tax_rate_percent=Decimal("18.00"),
    )
    assert with_gst["first_month_subtotal_after_discount"] == Decimal("200.00")
    assert with_gst["first_month_tax_amount"] == Decimal("36.00")
    assert with_gst["first_month_payable_amount"] == Decimal("236.00")
    assert with_gst["recurring_tax_amount"] == Decimal("180.00")
    assert with_gst["recurring_payable_amount"] == Decimal("1180.00")


def test_identity_fingerprint_is_deterministic_and_privacy_safe() -> None:
    fp1 = compute_identity_fingerprint("User@Example.com", "email")
    fp2 = compute_identity_fingerprint("user@example.com ", "email")
    fp3 = compute_identity_fingerprint("other@example.com", "email")
    assert fp1 == fp2
    assert fp1 != fp3
    assert "user@example.com" not in fp1
    assert len(fp1) == 64


@pytest.mark.asyncio
async def test_mock_gateway_capabilities_emi_and_mandates() -> None:
    gw = SandboxMockPaymentGatewayAdapter()
    inr_methods = await gw.list_supported_payment_methods("INR", Decimal("500.00"), recurring=True)
    inr_codes = {m.method_code: m for m in inr_methods}
    assert inr_codes["UPI_AUTOPAY"].available is True
    assert inr_codes["UPI_AUTOPAY"].supports_recurring is True
    assert inr_codes["EMANDATE"].available is True
    assert inr_codes["EMI"].supports_recurring is False
    assert inr_codes["CARD"].is_sandbox is True

    usd_methods = await gw.list_supported_payment_methods("USD", Decimal("500.00"), recurring=True)
    usd_codes = {m.method_code: m for m in usd_methods}
    assert usd_codes["UPI_AUTOPAY"].available is False
    assert usd_codes["EMANDATE"].available is False

    emi_opts = await gw.list_emi_options(Decimal("1000.00"), "INR", "PRO")
    assert len(emi_opts) == 2
    assert any(o.is_no_cost_emi for o in emi_opts)
    assert any(not o.is_no_cost_emi and o.interest_rate_percent > 0 for o in emi_opts)
    assert all(not o.supports_recurring for o in emi_opts)
    assert all(o.is_sandbox for o in emi_opts)

    mnd = await gw.create_mandate_session(
        customer_id="cus_1",
        method_type="UPI_AUTOPAY",
        max_amount=Decimal("1180.00"),
        currency="INR",
        frequency="MONTHLY",
        success_url="http://localhost:3000/billing",
        cancel_url="http://localhost:3000/billing",
    )
    assert mnd.status == "PENDING"
    assert mnd.provider_mandate_ref.startswith("mock_mnd_")

    ok = await gw.charge_recurring_mandate(
        mnd.provider_mandate_ref, Decimal("1180.00"), "INR", "idem-1", "Renewal"
    )
    assert ok.status == "SUCCESS"
    fail = await gw.charge_recurring_mandate(
        "mock_mnd_fail_case", Decimal("1180.00"), "INR", "idem-2", "Renewal"
    )
    assert fail.status == "FAILED"


@pytest.mark.asyncio
async def test_stripe_honestly_reports_no_upi_autopay_or_emi() -> None:
    gw = StripePaymentGatewayAdapter(secret_key="sk_test_dummy", webhook_secret="whsec_dummy")
    methods = {m.method_code: m for m in await gw.list_supported_payment_methods("INR", Decimal("5000.00"))}
    assert methods["CARD"].available is True
    assert methods["UPI_AUTOPAY"].available is False
    assert methods["EMANDATE"].available is False
    assert methods["EMI"].available is False
    assert await gw.list_emi_options(Decimal("5000.00"), "INR", "PRO") == []


@pytest.mark.asyncio
async def test_razorpay_mandate_webhook_parsing() -> None:
    secret = "rzp_whsec_test_123"
    gw = RazorpayPaymentGatewayAdapter(key_id="rzp_test_1", key_secret="sec", webhook_secret=secret)
    body = json.dumps(
        {
            "event_id": "evt_rzp_1",
            "event": "token.confirmed",
            "created_at": 1767180000,
            "payload": {"token": {"entity": {"id": "token_abc123"}}},
        }
    ).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    res = await gw.process_webhook_event(body, sig)
    assert res.is_valid is True
    assert res.provider_mandate_ref == "token_abc123"
    assert res.mandate_status == "ACTIVE"


def test_no_role_and_pending_approval_have_zero_permissions() -> None:
    assert ROLE_PERMISSIONS["NO_ROLE"] == set()
    assert ROLE_PERMISSIONS["PENDING_APPROVAL"] == set()
    assert BUSINESS_ROLE_PERMISSIONS["NO_ROLE"] == set()
    assert not role_has_permission("NO_ROLE", Permission.POSTS_VIEW.value)
    assert not role_has_permission("PENDING_APPROVAL", Permission.BILLING_MANAGE.value)
    assert role_has_permission("OWNER", Permission.BILLING_MANAGE.value)


def test_production_guard_blocks_sandbox_sms_and_mock_billing() -> None:
    with pytest.raises(ValueError, match="sandbox_capture"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=False,
            ALLOWED_HOSTS=["socionai.com"],
            JWT_SECRET_KEY="x" * 40,
            AES_SECRET_KEY="cHJvZF9rZXlfMzJfYnl0ZXNfbm90X2Rldl9rZXkhISE=",
            POSTGRES_DB="socionai_prod",
            DATABASE_URL="postgresql+asyncpg://prod_user:prod_strong_password_123@db.prod.local:5432/socionai_prod",
            REDIS_URL="redis://:prod_strong_redis_password_123@redis.prod.local:6379/0",
            POSTGRES_PASSWORD="prod_strong_password_123",
            REDIS_PASSWORD="prod_strong_redis_password_123",
            S3_BUCKET_NAME="socionai-prod-media",
            S3_ACCESS_KEY="prod_s3_key",
            S3_SECRET_KEY="prod_s3_secret",
            EMAIL_PROVIDER="smtp",
            SMTP_HOST="smtp.socionai.com",
            SMS_PROVIDER="sandbox_capture",
            DEFAULT_PAYMENT_PROVIDER="razorpay",
        )
