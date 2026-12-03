"""
In-Process Secret Redaction & Bounded Telemetry Buffers for APM, Logs, and Celery Jobs.
Avoids synchronous database overhead on every HTTP request or log line while capturing
real, sanitized operational telemetry for the Enterprise Control Center.
"""

from __future__ import annotations

import hashlib
import re
from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "token",
        "access_token",
        "refresh_token",
        "api_key",
        "apikey",
        "authorization",
        "cookie",
        "set-cookie",
        "private_key",
        "client_secret",
        "webhook_secret",
        "otp",
        "otp_code",
        "pin",
        "ephemeral_pin",
        "credentials",
        "dsn",
    }
)

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b"), "[REDACTED_JWT]"),
    (re.compile(r"\b(sk|rk|pk)_(live|test)_[A-Za-z0-9]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED_GH_TOKEN]"),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|token|api_key|client_secret|authorization)\s*[:=]\s*([^\s,;\"']+)"
        ),
        r"\1=[REDACTED]",
    ),
    (re.compile(r"(?i)(postgres(?:ql)?(?:\+\w+)?|redis)://[^@\s]+@"), r"\1://[REDACTED]@"),
)

_LOCK = Lock()
_APM_BUFFER: deque[dict[str, Any]] = deque(maxlen=2000)
_LOG_BUFFER: deque[dict[str, Any]] = deque(maxlen=1000)
_JOB_BUFFER: dict[str, dict[str, Any]] = {}
_JOB_ORDER: deque[str] = deque(maxlen=500)


def redact_sensitive_text(value: str | None) -> str:
    """Masks tokens, passwords, connection credentials, and secret strings."""
    if not value:
        return ""
    masked = value
    for pattern, replacement in _SECRET_PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked


def redact_sensitive_dict(data: Any, *, depth: int = 0) -> Any:
    """Recursively masks sensitive keys and string patterns in structured payloads."""
    if depth > 5:
        return "[TRUNCATED]"
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for k, v in data.items():
            key_str = str(k)
            if key_str.lower() in _SENSITIVE_KEYS or any(
                s in key_str.lower() for s in ("secret", "password", "token", "api_key", "private")
            ):
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = redact_sensitive_dict(v, depth=depth + 1)
        return sanitized
    if isinstance(data, (list, tuple)):
        return [redact_sensitive_dict(item, depth=depth + 1) for item in data[:50]]
    if isinstance(data, str):
        return redact_sensitive_text(data[:1000])
    return data


def sanitize_endpoint(path: str) -> str:
    """Strips query strings from endpoint paths before recording APM metrics."""
    clean = path.partition("?")[0]
    return clean[:255]


def compute_error_group_key(service_key: str, message: str) -> str:
    """Computes a stable grouping fingerprint for normalized operational errors."""
    normalized = re.sub(r"\b[0-9a-f]{8}-[0-9a-f-]{27}\b", "<uuid>", message.lower())
    normalized = re.sub(r"\b\d+\b", "<n>", normalized)
    digest = hashlib.sha256(f"{service_key}:{normalized[:200]}".encode()).hexdigest()[:12]
    return f"err_{digest}"


def record_apm_sample(
    *,
    environment_key: str,
    application: str,
    service_key: str,
    endpoint: str,
    http_method: str | None,
    status_code: int | None,
    duration_ms: float,
    error_category: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    entry = {
        "environment_key": environment_key,
        "application": application,
        "service_key": service_key,
        "endpoint": sanitize_endpoint(endpoint),
        "http_method": http_method,
        "status_code": status_code,
        "error_category": error_category,
        "duration_ms": round(float(duration_ms), 2),
        "recorded_at": datetime.now(timezone.utc),
        "metadata_json": redact_sensitive_dict(metadata or {}),
    }
    with _LOCK:
        _APM_BUFFER.append(entry)


def get_apm_samples() -> list[dict[str, Any]]:
    with _LOCK:
        return list(_APM_BUFFER)


def record_log_entry(
    *,
    environment_key: str,
    log_category: str,
    severity: str,
    service_key: str,
    correlation_id: str | None,
    message: str,
    context: dict[str, Any] | None = None,
) -> None:
    redacted_msg = redact_sensitive_text(message)[:2000]
    err_group = (
        compute_error_group_key(service_key, redacted_msg)
        if severity in ("ERROR", "CRITICAL")
        else None
    )
    entry = {
        "environment_key": environment_key,
        "log_category": log_category,
        "severity": severity,
        "service_key": service_key,
        "correlation_id": correlation_id,
        "request_id": correlation_id,
        "error_group_key": err_group,
        "message": redacted_msg,
        "context_json": redact_sensitive_dict(context or {}),
        "recorded_at": datetime.now(timezone.utc),
    }
    with _LOCK:
        _LOG_BUFFER.append(entry)


def get_log_entries() -> list[dict[str, Any]]:
    with _LOCK:
        return list(_LOG_BUFFER)


def record_job_event(
    *,
    task_id: str,
    task_name: str,
    queue_name: str = "default",
    status: str,
    duration_ms: float | None = None,
    retry_count: int = 0,
    error_summary: str | None = None,
) -> None:
    module_name = "core"
    parts = task_name.split(".")
    if "modules" in parts:
        idx = parts.index("modules")
        if idx + 1 < len(parts):
            module_name = parts[idx + 1]
    now = datetime.now(timezone.utc)
    with _LOCK:
        existing = _JOB_BUFFER.get(task_id)
        if existing is None:
            if len(_JOB_ORDER) == _JOB_ORDER.maxlen:
                oldest = _JOB_ORDER.popleft()
                _JOB_BUFFER.pop(oldest, None)
            _JOB_ORDER.append(task_id)
            existing = {
                "task_id": task_id,
                "task_name": task_name,
                "queue_name": queue_name,
                "module_name": module_name,
                "status": status,
                "retry_count": retry_count,
                "duration_ms": duration_ms,
                "error_summary": redact_sensitive_text(error_summary)[:500]
                if error_summary
                else None,
                "queued_at": now,
                "started_at": now if status == "RUNNING" else None,
                "completed_at": now if status in ("COMPLETED", "FAILED", "CANCELLED") else None,
            }
            _JOB_BUFFER[task_id] = existing
        else:
            existing["status"] = status
            existing["retry_count"] = max(existing["retry_count"], retry_count)
            if duration_ms is not None:
                existing["duration_ms"] = round(float(duration_ms), 2)
            if error_summary:
                existing["error_summary"] = redact_sensitive_text(error_summary)[:500]
            if status == "RUNNING" and existing["started_at"] is None:
                existing["started_at"] = now
            if status in ("COMPLETED", "FAILED", "CANCELLED"):
                existing["completed_at"] = now


def get_job_events() -> list[dict[str, Any]]:
    with _LOCK:
        return list(_JOB_BUFFER.values())
