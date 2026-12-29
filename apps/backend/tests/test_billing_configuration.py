"""Payment configuration is recognized and isolated without activating providers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.exceptions import BasePlatformException
from app.modules.billing.gateways import factory
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.gateways.razorpay import RazorpayPaymentGatewayAdapter
from app.modules.billing.gateways.stripe import StripePaymentGatewayAdapter

ROOT = Path(__file__).resolve().parents[3]
PRIVATE_FIELDS = (
    "STRIPE_SECRET_KEY",
    "STRIPE_WEBHOOK_SECRET",
    "RAZORPAY_KEY_SECRET",
    "RAZORPAY_WEBHOOK_SECRET",
)
CREDENTIAL_FIELDS = (*PRIVATE_FIELDS, "STRIPE_PUBLISHABLE_KEY", "RAZORPAY_KEY_ID")
PAYMENT_FIELDS = ("DEFAULT_PAYMENT_PROVIDER", *CREDENTIAL_FIELDS)
ENVIRONMENTS = ("development", "testing", "sandbox", "qa", "staging", "production")


@pytest.fixture(autouse=True)
def isolated_payment_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in PAYMENT_FIELDS:
        monkeypatch.delenv(name, raising=False)


def configuration(environment: str = "testing", **overrides: object) -> Settings:
    values = {
        "_env_file": None,
        "ENVIRONMENT": environment,
        "DEBUG": False,
        "ENABLE_SANDBOX_MODE": environment != "production",
        "JWT_SECRET_KEY": "isolated-configuration-signing-material-12345",
        "AES_SECRET_KEY": "eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg=",
        "POSTGRES_PASSWORD": "isolated-database-value",
        "REDIS_PASSWORD": "isolated-cache-value",
        "POSTGRES_DB": "billing_config",
        "DATABASE_URL": "postgresql+asyncpg://config_user:fixture@localhost/billing_config",
        "MIGRATION_DATABASE_URL": None,
        "S3_ACCESS_KEY": "isolated-s3-access-key",
        "S3_SECRET_KEY": "isolated-s3-secret-key",
        "S3_BUCKET_NAME": "billing-config",
        "ALLOWED_HOSTS": ["api.example.invalid"],
        "EMAIL_PROVIDER": "smtp",
        "SMTP_HOST": "smtp.example.invalid",
        **overrides,
    }
    return Settings(**values)


def provider_values(environment: str) -> dict[str, str]:
    mode = "live" if environment == "production" else "test"
    return {
        "STRIPE_SECRET_KEY": f"sk_{mode}_configuration_only",
        "STRIPE_WEBHOOK_SECRET": "whsec_configuration_only",
        "STRIPE_PUBLISHABLE_KEY": f"pk_{mode}_configuration_only",
        "RAZORPAY_KEY_ID": f"rzp_{mode}_configuration_only",
        "RAZORPAY_KEY_SECRET": "opaque-configuration-only",
        "RAZORPAY_WEBHOOK_SECRET": "separate-webhook-configuration-only",
    }


def test_defaults_leave_all_payment_credentials_empty() -> None:
    settings = configuration()
    assert settings.DEFAULT_PAYMENT_PROVIDER == "mock"
    for name in CREDENTIAL_FIELDS:
        value = getattr(settings, name)
        assert (value.get_secret_value() if isinstance(value, SecretStr) else value) == ""


@pytest.mark.parametrize("environment", ENVIRONMENTS)
@pytest.mark.parametrize("stripe_prefix", ["sk", "rk"])
def test_matching_environment_keys_are_recognized(environment: str, stripe_prefix: str) -> None:
    values = provider_values(environment)
    values["STRIPE_SECRET_KEY"] = values["STRIPE_SECRET_KEY"].replace("sk_", stripe_prefix + "_", 1)
    settings = configuration(environment, **values)
    for name, expected in values.items():
        value = getattr(settings, name)
        assert (value.get_secret_value() if isinstance(value, SecretStr) else value) == expected


@pytest.mark.parametrize("environment", ENVIRONMENTS)
@pytest.mark.parametrize(
    ("field", "prefix"),
    [
        ("STRIPE_SECRET_KEY", "sk"),
        ("STRIPE_SECRET_KEY", "rk"),
        ("STRIPE_PUBLISHABLE_KEY", "pk"),
        ("RAZORPAY_KEY_ID", "rzp"),
    ],
)
def test_cross_environment_keys_reject_without_echoing_input(
    environment: str, field: str, prefix: str
) -> None:
    other_mode = "test" if environment == "production" else "live"
    value = f"{prefix}_{other_mode}_private_configuration_marker"
    with pytest.raises(ValidationError) as error:
        configuration(environment, **{field: value})
    assert field in str(error.value)
    assert value not in str(error.value)
    assert "input_value=" not in str(error.value)


@pytest.mark.parametrize(
    "value", ["sk_test_configuration_only", "whsec_", "invalid-webhook-configuration"]
)
def test_stripe_webhook_secret_is_not_an_api_key(value: str) -> None:
    with pytest.raises(ValidationError, match="separate whsec_") as error:
        configuration(STRIPE_WEBHOOK_SECRET=value)
    assert "input_value=" not in str(error.value)
    if value != "whsec_":
        assert value not in str(error.value)


def test_opaque_razorpay_api_secret_needs_mode_identifying_key_id() -> None:
    with pytest.raises(ValidationError, match="requires RAZORPAY_KEY_ID"):
        configuration(RAZORPAY_KEY_SECRET="opaque-configuration-only")


def test_private_fields_are_masked_and_excluded_from_serialization() -> None:
    values = provider_values("testing")
    settings = configuration(**values)
    rendered = (
        repr(settings)
        + str(settings)
        + settings.model_dump_json()
        + json.dumps(settings.model_dump(mode="json"))
    )
    for name in PRIVATE_FIELDS:
        assert isinstance(getattr(settings, name), SecretStr)
        assert values[name] not in rendered
        assert name not in settings.model_dump()
    assert settings.STRIPE_PUBLISHABLE_KEY == values["STRIPE_PUBLISHABLE_KEY"]


def test_unrelated_validation_failure_hides_the_complete_secret_input() -> None:
    values = provider_values("testing")
    with pytest.raises(ValidationError) as error:
        configuration(DEFAULT_PAYMENT_PROVIDER="unsupported-provider", **values)
    text = str(error.value)
    assert "input_value=" not in text
    assert all(value not in text for value in values.values())


def test_payment_values_are_loaded_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {"DEFAULT_PAYMENT_PROVIDER": "stripe", **provider_values("testing")}
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    settings = configuration()
    assert settings.DEFAULT_PAYMENT_PROVIDER == "stripe"
    assert settings.STRIPE_SECRET_KEY.get_secret_value() == values["STRIPE_SECRET_KEY"]
    assert settings.RAZORPAY_KEY_SECRET.get_secret_value() == values["RAZORPAY_KEY_SECRET"]


@pytest.mark.parametrize("provider", ["mock", "stripe", "razorpay"])
@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_configuration_does_not_activate_unimplemented_providers(
    provider: str, environment: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = configuration(
        environment,
        DEFAULT_PAYMENT_PROVIDER=provider,
        ENABLE_SANDBOX_MODE=False,
        **provider_values(environment),
    )
    monkeypatch.setattr(factory, "settings", settings)
    if environment in {"development", "testing", "sandbox"}:
        assert isinstance(factory.get_payment_gateway(), SandboxMockPaymentGatewayAdapter)
    elif provider == "stripe":
        assert isinstance(factory.get_payment_gateway(), StripePaymentGatewayAdapter)
    elif provider == "razorpay":
        assert isinstance(factory.get_payment_gateway(), RazorpayPaymentGatewayAdapter)
    else:
        with pytest.raises(BasePlatformException) as error:
            factory.get_payment_gateway()
        assert error.value.code == "BILLING_PROVIDER_UNAVAILABLE"
        assert error.value.status_code == 503


@pytest.mark.parametrize("provider", ["mock", "stripe", "razorpay"])
def test_missing_credentials_do_not_enable_live_billing(
    provider: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = configuration(
        "production", DEFAULT_PAYMENT_PROVIDER=provider, ENABLE_SANDBOX_MODE=False
    )
    monkeypatch.setattr(factory, "settings", settings)
    with pytest.raises(BasePlatformException) as error:
        factory.get_payment_gateway()
    assert error.value.status_code == 503


@pytest.mark.parametrize(
    "name", [".env.example", ".env.dev.example", ".env.qa.example", ".env.production.example"]
)
def test_templates_have_blank_credentials_and_mock_default(name: str) -> None:
    entries = dict(
        line.split("=", 1)
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    assert entries["DEFAULT_PAYMENT_PROVIDER"] == "mock"
    assert all(entries[field] == "" for field in CREDENTIAL_FIELDS)


def test_compose_provider_values_reach_only_backend_consumers() -> None:
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    for name, service in services.items():
        environment = service.get("environment", {})
        expected = set(PAYMENT_FIELDS) if name in {"backend", "worker", "beat"} else set()
        assert set(PAYMENT_FIELDS).intersection(environment) == expected
        for field in expected:
            default = "mock" if field == "DEFAULT_PAYMENT_PROVIDER" else ""
            assert environment[field] == "${" + field + ":-" + default + "}"
