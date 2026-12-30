"""
Lightweight, zero-dependency Prometheus metrics collector for SocionAI.

Tracks bounded-cardinality HTTP request counts, duration sums/counts,
rate-limit rejections, and active SSE realtime connections.
"""

from __future__ import annotations

import re
import threading

_UUID_SEGMENT_RE = re.compile(
    r"/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_NUMERIC_SEGMENT_RE = re.compile(r"/\d+(?=/|$)")

_LOCK = threading.Lock()
_REQUEST_COUNTS: dict[tuple[str, str, int], int] = {}
_DURATION_SUMS: dict[tuple[str, str], float] = {}
_DURATION_COUNTS: dict[tuple[str, str], int] = {}
_RATE_LIMIT_HITS: dict[str, int] = {}
_ACTIVE_REALTIME_CONNECTIONS = 0
_MAX_LABEL_KEYS = 2_000


def normalize_metric_path(path: str) -> str:
    """Collapse dynamic UUID and numeric segments to keep label cardinality bounded."""
    normalized = _UUID_SEGMENT_RE.sub("/:id", path)
    normalized = _NUMERIC_SEGMENT_RE.sub("/:n", normalized)
    return normalized[:120]


def record_http_request(method: str, path: str, status_code: int, duration_ms: float) -> None:
    norm_path = normalize_metric_path(path)
    norm_method = method.upper()[:10]
    duration_seconds = max(duration_ms, 0.0) / 1000.0
    with _LOCK:
        if (
            len(_REQUEST_COUNTS) < _MAX_LABEL_KEYS
            or (norm_method, norm_path, status_code) in _REQUEST_COUNTS
        ):
            key = (norm_method, norm_path, int(status_code))
            _REQUEST_COUNTS[key] = _REQUEST_COUNTS.get(key, 0) + 1
        dkey = (norm_method, norm_path)
        if len(_DURATION_SUMS) < _MAX_LABEL_KEYS or dkey in _DURATION_SUMS:
            _DURATION_SUMS[dkey] = _DURATION_SUMS.get(dkey, 0.0) + duration_seconds
            _DURATION_COUNTS[dkey] = _DURATION_COUNTS.get(dkey, 0) + 1


def record_rate_limit_exceeded(scope: str) -> None:
    safe_scope = scope[:64]
    with _LOCK:
        if len(_RATE_LIMIT_HITS) < _MAX_LABEL_KEYS or safe_scope in _RATE_LIMIT_HITS:
            _RATE_LIMIT_HITS[safe_scope] = _RATE_LIMIT_HITS.get(safe_scope, 0) + 1


def adjust_realtime_connections(delta: int) -> None:
    global _ACTIVE_REALTIME_CONNECTIONS
    with _LOCK:
        _ACTIVE_REALTIME_CONNECTIONS = max(0, _ACTIVE_REALTIME_CONNECTIONS + delta)


def _escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def render_prometheus_metrics() -> str:
    """Render collected metrics in Prometheus text exposition format 0.0.4."""
    lines: list[str] = [
        "# HELP socionai_http_requests_total Total HTTP requests handled by FastAPI.",
        "# TYPE socionai_http_requests_total counter",
    ]
    with _LOCK:
        req_items = sorted(_REQUEST_COUNTS.items())
        dur_sums = dict(_DURATION_SUMS)
        dur_counts = dict(_DURATION_COUNTS)
        rl_items = sorted(_RATE_LIMIT_HITS.items())
        active_sse = _ACTIVE_REALTIME_CONNECTIONS

    for (method, path, status_code), count in req_items:
        lines.append(
            f'socionai_http_requests_total{{method="{_escape_label(method)}",'
            f'path="{_escape_label(path)}",status="{status_code}"}} {count}'
        )

    lines.extend(
        [
            "# HELP socionai_http_request_duration_seconds Cumulative HTTP request latency.",
            "# TYPE socionai_http_request_duration_seconds summary",
        ]
    )
    for method, path in sorted(dur_sums.keys()):
        lines.append(
            f'socionai_http_request_duration_seconds_sum{{method="{_escape_label(method)}",'
            f'path="{_escape_label(path)}"}} {dur_sums[(method, path)]:.6f}'
        )
        lines.append(
            f'socionai_http_request_duration_seconds_count{{method="{_escape_label(method)}",'
            f'path="{_escape_label(path)}"}} {dur_counts[(method, path)]}'
        )

    lines.extend(
        [
            "# HELP socionai_rate_limit_exceeded_total Total requests rejected with HTTP 429.",
            "# TYPE socionai_rate_limit_exceeded_total counter",
        ]
    )
    for scope, count in rl_items:
        lines.append(
            f'socionai_rate_limit_exceeded_total{{scope="{_escape_label(scope)}"}} {count}'
        )

    lines.extend(
        [
            "# HELP socionai_realtime_connections_active Active SSE client connections.",
            "# TYPE socionai_realtime_connections_active gauge",
            f"socionai_realtime_connections_active {active_sse}",
            "",
        ]
    )
    return "\n".join(lines)
