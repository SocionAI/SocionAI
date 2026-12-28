"""Explicit native configuration cannot fall back to an unrelated cwd .env."""

from collections.abc import Generator
from pathlib import Path

import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def isolated_settings_cache(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    for name in (
        "SOCIONAI_ENV_FILE",
        "MIGRATION_DATABASE_URL",
        "SMTP_PASSWORD",
        "S3_PUBLIC_ENDPOINT_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_selected_blank_values_do_not_fall_back_to_cwd_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text(
        "MIGRATION_DATABASE_URL=postgresql+asyncpg://remote.invalid/private\n"
        "SMTP_PASSWORD=private-relay-value\nS3_PUBLIC_ENDPOINT_URL=https://remote.invalid\n",
        encoding="utf-8",
    )
    selected = tmp_path / "selected-dev.env"
    selected.write_text(
        "MIGRATION_DATABASE_URL=\nSMTP_PASSWORD=\nS3_PUBLIC_ENDPOINT_URL=\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOCIONAI_ENV_FILE", str(selected))
    configured = get_settings()
    assert configured.MIGRATION_DATABASE_URL == ""
    assert configured.alembic_database_url == configured.DATABASE_URL
    assert configured.SMTP_PASSWORD == ""
    assert configured.S3_PUBLIC_ENDPOINT_URL == ""


@pytest.mark.parametrize("selected", ["", " ", "missing-dev.env"])
def test_missing_explicit_configuration_never_falls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, selected: str
) -> None:
    (tmp_path / ".env").write_text("APP_NAME=Wrong file\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOCIONAI_ENV_FILE", selected)
    with pytest.raises(ValueError, match="explicitly selected application environment file"):
        get_settings()


def test_default_dotenv_behavior_remains_when_no_file_is_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("APP_NAME", raising=False)
    (tmp_path / ".env").write_text("APP_NAME=SocionAI fixture\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert get_settings().APP_NAME == "SocionAI fixture"
