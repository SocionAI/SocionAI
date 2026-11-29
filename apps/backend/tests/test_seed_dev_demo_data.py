"""
Unit tests verifying DEV Demo Data Seeder production safety guardrooms and idempotent API helpers.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


@pytest.mark.asyncio
async def test_dev_demo_seeder_refuses_production_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import seed_dev_demo_data

    importlib.reload(seed_dev_demo_data)
    monkeypatch.setattr(
        seed_dev_demo_data,
        "get_settings",
        lambda: SimpleNamespace(ENVIRONMENT="production"),
    )

    with pytest.raises(RuntimeError, match="production"):
        await seed_dev_demo_data.seed_dev_demo_data()


@pytest.mark.asyncio
async def test_api_helper_adds_idempotency_and_raises_on_unexpected_status() -> None:
    import seed_dev_demo_data

    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = 201
    mock_resp.json.return_value = {"success": True, "data": {"id": "123"}}

    mock_client = MagicMock(spec=httpx.AsyncClient)
    mock_client.request = AsyncMock(return_value=mock_resp)

    res = await seed_dev_demo_data._api(
        mock_client,
        "POST",
        "/api/v1/campaigns",
        token="jwt-1",
        org_id="org-1",
        json_body={"name": "Demo"},
    )
    assert res["data"]["id"] == "123"
    call_kwargs = mock_client.request.call_args.kwargs
    assert call_kwargs["headers"]["Authorization"] == "Bearer jwt-1"
    assert call_kwargs["headers"]["X-Organization-ID"] == "org-1"
    assert "Idempotency-Key" in call_kwargs["headers"]

    err_resp = MagicMock(spec=httpx.Response)
    err_resp.status_code = 500
    err_resp.text = "Internal Error"
    mock_client.request = AsyncMock(return_value=err_resp)

    with pytest.raises(RuntimeError, match="500"):
        await seed_dev_demo_data._api(
            mock_client,
            "GET",
            "/api/v1/businesses",
            token="jwt-1",
            label="List businesses",
        )
