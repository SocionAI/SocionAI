"""
Shared Fixtures & Evidence Collector for Full-Stack Backend E2E Tests.
Executes real HTTP requests against FastAPI and records structured JSON traces
for inclusion in the unified HTML automation report.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import pytest


def _default_evidence_dir() -> Path:
    repo_root = Path(__file__).resolve().parents[4]
    env_dir = os.environ.get("E2E_EVIDENCE_DIR")
    return Path(env_dir) if env_dir else repo_root / "reports" / "e2e" / "evidence"


class EvidenceRecorder:
    """Collects verified HTTP traces and infrastructure checks for HTML reporting."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.api_traces: list[dict[str, Any]] = []
        self.infra_checks: list[dict[str, Any]] = []
        self.isolation_checks: list[dict[str, Any]] = []

    def record_api(
        self,
        *,
        test_name: str,
        method: str,
        path: str,
        status_code: int,
        elapsed_ms: float,
        summary: str,
    ) -> None:
        self.api_traces.append(
            {
                "test_name": test_name,
                "method": method,
                "path": path,
                "status_code": status_code,
                "elapsed_ms": round(elapsed_ms, 2),
                "summary": summary,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def record_infra(self, name: str, status: str, detail: str) -> None:
        self.infra_checks.append(
            {
                "name": name,
                "status": status,
                "detail": detail,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def record_isolation(
        self, scenario: str, expected_status: int, actual_status: int, passed: bool
    ) -> None:
        self.isolation_checks.append(
            {
                "scenario": scenario,
                "expected_status": expected_status,
                "actual_status": actual_status,
                "passed": passed,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def flush(self) -> Path:
        dest = self.output_dir / "backend_evidence.json"
        payload = {
            "started_at": self.started_at,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "api_traces": self.api_traces,
            "infra_checks": self.infra_checks,
            "isolation_checks": self.isolation_checks,
        }
        dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return dest


class TrackedClient:
    """Thin httpx wrapper logging HTTP status and latency without persisting secrets."""

    def __init__(self, base_url: str, recorder: EvidenceRecorder) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=20.0)
        self._recorder = recorder

    def request(
        self,
        method: str,
        path: str,
        *,
        test_name: str,
        summary: str,
        token: str | None = None,
        org_id: str | None = None,
        idempotency_key: str | None = None,
        json_body: dict[str, Any] | None = None,
        content_bytes: bytes | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        headers: dict[str, str] = dict(extra_headers or {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if org_id:
            headers["X-Organization-ID"] = org_id
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        t0 = time.perf_counter()
        if content_bytes is not None:
            resp = self._client.request(method, path, headers=headers, content=content_bytes)
        else:
            resp = self._client.request(method, path, headers=headers, json=json_body)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self._recorder.record_api(
            test_name=test_name,
            method=method,
            path=path,
            status_code=resp.status_code,
            elapsed_ms=elapsed_ms,
            summary=summary,
        )
        return resp

    def close(self) -> None:
        self._client.close()


@pytest.fixture(scope="session")
def api_base_url() -> str:
    return os.environ.get("E2E_API_BASE_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture(scope="session")
def run_id() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture(scope="session")
def evidence() -> Generator[EvidenceRecorder, None, None]:
    recorder = EvidenceRecorder(_default_evidence_dir())
    yield recorder
    recorder.flush()


@pytest.fixture(scope="session")
def api_client(
    api_base_url: str, evidence: EvidenceRecorder
) -> Generator[TrackedClient, None, None]:
    client = TrackedClient(api_base_url, evidence)
    yield client
    client.close()
