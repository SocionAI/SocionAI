"""
SSRF Protection Utilities for Outbound Webhook, Discovery, and Provider URL Validation.
Implements ARB-SEC-001: DNS resolution checks blocking RFC 1918, RFC 3927 link-local,
loopback, ULA, multicast, and cloud instance metadata targets.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

from fastapi import status

from app.core.exceptions import BasePlatformException

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata",
        "instance-data",
        "169.254.169.254",
    }
)

_BLOCKED_METADATA_IPS = frozenset(
    {
        ipaddress.ip_address("169.254.169.254"),
        ipaddress.ip_address("fd00:ec2::254"),
    }
)


class SSRFBlockedException(BasePlatformException):
    """Raised when an external URL resolves to or targets an unsafe internal network."""

    def __init__(self, target: str, reason: str):
        super().__init__(
            message=f"Blocked unsafe external URL target: {reason}",
            code="SECURITY_BLOCKED_TARGET",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"reason": reason, "host": urlparse(target).hostname or "unknown"},
        )


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj in _BLOCKED_METADATA_IPS
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or (isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.is_site_local)
    )


def validate_external_url_sync(
    url: str,
    *,
    require_https: bool = True,
    resolve_dns: bool = True,
) -> str:
    """
    Validates that a URL uses an allowed scheme and does not resolve to private/metadata IPs.
    """
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    allowed_schemes = {"https"} if require_https else {"https", "http"}
    if scheme not in allowed_schemes:
        raise SSRFBlockedException(url, f"Unsupported URL scheme '{scheme or 'missing'}'.")

    if not parsed.netloc or not parsed.hostname:
        raise SSRFBlockedException(url, "URL hostname is missing.")

    hostname = parsed.hostname.lower().rstrip(".")
    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith((".internal", ".local", ".localhost")):
        raise SSRFBlockedException(url, f"Forbidden internal hostname '{hostname}'.")

    # Reject direct IP literals on private/reserved networks
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_forbidden_ip(literal_ip):
            raise SSRFBlockedException(url, "Direct IP targets private or reserved network space.")
        return url.strip()

    if resolve_dns:
        try:
            addr_infos = socket.getaddrinfo(hostname, parsed.port or 443, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise SSRFBlockedException(url, f"DNS resolution failed for '{hostname}'.") from exc

        for _, _, _, _, sockaddr in addr_infos:
            resolved_ip_raw = sockaddr[0]
            # Strip IPv6 zone identifier if present
            resolved_ip_clean = resolved_ip_raw.split("%", 1)[0]
            resolved_ip = ipaddress.ip_address(resolved_ip_clean)
            if _is_forbidden_ip(resolved_ip):
                raise SSRFBlockedException(
                    url, f"Hostname '{hostname}' resolved to forbidden non-public IP address."
                )

    return url.strip()


async def validate_external_url(
    url: str,
    *,
    require_https: bool = True,
    resolve_dns: bool = True,
) -> str:
    """Async wrapper running blocking DNS checks in a worker thread pool."""
    return await asyncio.to_thread(
        validate_external_url_sync,
        url,
        require_https=require_https,
        resolve_dns=resolve_dns,
    )
