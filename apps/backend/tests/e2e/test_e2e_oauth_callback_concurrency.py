"""Concurrent sandbox callbacks must consume one authorization state exactly once."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import httpx

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_concurrent_oauth_callbacks_establish_one_connection(
    api_client: TrackedClient,
    api_base_url: str,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    name = "test_concurrent_oauth_callbacks_establish_one_connection"
    email = f"oauth-race-admin-{run_id}@example.com"
    password = f"RaceAdmin!{run_id}"
    await _ensure_platform_admin_account(email, password, "OAuth Race Administrator")
    login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=name,
        summary="Authenticate sandbox catalogue administrator",
        json_body={"email": email, "password": password},
    )
    assert login.status_code == 200
    admin = login.json()["data"]["access_token"]
    seeded = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=name,
        summary="Prepare provider catalogue",
        token=admin,
        idempotency_key=str(uuid4()),
    )
    assert seeded.status_code == 200
    token, org_id = _register_and_subscribe_org_owner(
        api_client, prefix="oauth-race", run_id=run_id, test_name=name
    )
    overview = api_client.request(
        "GET",
        "/api/v1/integrations/overview",
        test_name=name,
        summary="Require sandbox adapter isolation before callback race",
        token=token,
        org_id=org_id,
    )
    assert overview.json()["data"]["sandbox_mode"] is True
    redirect = "http://localhost:3001/integrations/callback"
    authorized = api_client.request(
        "POST",
        "/api/v1/integrations/providers/facebook/authorize",
        test_name=name,
        summary="Create one single-use authorization state",
        token=token,
        org_id=org_id,
        idempotency_key=str(uuid4()),
        json_body={"redirect_uri": redirect},
    )
    assert authorized.status_code == 201
    state = authorized.json()["data"]["state"]
    barrier = Barrier(2)

    def callback() -> httpx.Response:
        with httpx.Client(base_url=api_base_url, timeout=45.0, trust_env=False) as client:
            barrier.wait(timeout=10)
            return client.post(
                "/api/v1/integrations/oauth/callback/facebook",
                headers={
                    "Authorization": f"Bearer {token}",
                    "X-Organization-ID": org_id,
                    "Idempotency-Key": str(uuid4()),
                },
                json={
                    "state": state,
                    "code": f"sandbox_race_code_{run_id}",
                    "redirect_uri": redirect,
                },
            )

    def race() -> list[httpx.Response]:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(callback) for _ in range(2)]
            return [future.result(timeout=50) for future in futures]

    responses = await asyncio.to_thread(race)
    assert sorted(response.status_code for response in responses) == [200, 400]
    rejected = next(response for response in responses if response.status_code == 400)
    assert rejected.json()["error"]["code"] == "REPLAYED_OAUTH_STATE"
    connections = api_client.request(
        "GET",
        "/api/v1/integrations/connections?provider_key=facebook",
        test_name=name,
        summary="Verify concurrent state consumption created exactly one connection",
        token=token,
        org_id=org_id,
    )
    assert connections.status_code == 200
    assert len(connections.json()["data"]) == 1
    evidence.record_infra(
        "Concurrent OAuth state consumption",
        "PASSED",
        "Two simultaneous sandbox callbacks produced one connection and one replay rejection.",
    )
