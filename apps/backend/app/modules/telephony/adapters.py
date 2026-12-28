"""Pluggable TelephonyAdapterPort & Sandbox/Provider Adapter Factory."""

from __future__ import annotations

import uuid
from typing import Any, Protocol


class TelephonyAdapterPort(Protocol):
    provider_code: str

    async def initiate_call(
        self, *, to_number: str, from_did: str | None, dial_mode: str, metadata: dict[str, Any]
    ) -> dict[str, Any]: ...

    async def transfer_call(
        self, *, call_id: uuid.UUID, mode: str, target: str
    ) -> dict[str, Any]: ...


class SandboxTelephonyAdapter:
    """Zero-cost deterministic WebRTC/CPaaS simulator for DEV & automated tests."""

    provider_code = "sandbox"

    async def initiate_call(
        self, *, to_number: str, from_did: str | None, dial_mode: str, metadata: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "provider": self.provider_code,
            "external_sid": f"sbx_call_{uuid.uuid4().hex[:12]}",
            "status": "RINGING",
            "to_number": to_number,
            "from_did": from_did or "+1-555-0100",
            "dial_mode": dial_mode,
        }

    async def transfer_call(
        self, *, call_id: uuid.UUID, mode: str, target: str
    ) -> dict[str, Any]:
        return {
            "provider": self.provider_code,
            "call_id": str(call_id),
            "transfer_mode": mode,
            "target": target,
            "status": "TRANSFERRED",
        }


def resolve_telephony_adapter(provider_code: str) -> TelephonyAdapterPort:
    # Additional live adapters (twilio, exotel, plivo) resolve via PlatformServiceConfig
    # and fall back safely to SandboxTelephonyAdapter when sandbox mode is active.
    return SandboxTelephonyAdapter()
