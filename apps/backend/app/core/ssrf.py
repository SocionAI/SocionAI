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
_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")


class SSRFBlockedException(BasePlatformException):
    """Raised when an external URL resolves to or targets an unsafe internal network."""

    def __init__(self, target: str, reason: str):
        super().__init__(
            message=f"Blocked unsafe external URL target: {reason}",
            code="SECURITY_BLOCKED_TARGET",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"reason": reason, "host": urlparse(target).hostname or "unknown"},
        )


def validate_ip_address(
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address,
    hostname: str = "",
) -> None:
    """Validate that an IPv4/IPv6 address (including IPv4-mapped IPv6) is publicly routable."""
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        validate_ip_address(ip_obj.ipv4_mapped, hostname)
        return
    if _is_forbidden_ip(ip_obj):
        raise SSRFBlockedException(
            f"https://{hostname}" if hostname else str(ip_obj),
            f"Hostname '{hostname or ip_obj}' resolved to forbidden non-public IP address.",
        )


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        return _is_forbidden_ip(ip_obj.ipv4_mapped)
    return (
        ip_obj in _BLOCKED_METADATA_IPS
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or (isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in _CGNAT_NETWORK)
        or (isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.is_site_local)
    )


def _is_non_standard_numeric_ipv4(hostname: str) -> bool:
    """Detect octal/hex/single-integer IPv4 forms (e.g. 2130706433, 0177.0.0.1, 0x7f.1)."""
    parts = hostname.split(".")
    if len(parts) == 1:
        if parts[0].isdigit() or parts[0].startswith(("0x", "0X")):
            return True
        return False
    if len(parts) <= 4 and all(
        p.startswith(("0x", "0X")) or (p.isdigit() and len(p) > 1 and p.startswith("0"))
        for p in parts
        if p
    ):
        return True
    if any(
        p.startswith(("0x", "0X")) or (p.isdigit() and len(p) > 1 and p.startswith("0"))
        for p in parts
    ):
        if all(p.isdigit() or p.startswith(("0x", "0X")) for p in parts if p):
            return True
    return False


def normalize_and_validate_host(
    raw_hostname: str,
    *,
    require_https: bool = False,
) -> tuple[str, ipaddress.IPv4Address | ipaddress.IPv6Address | None]:
    """Normalize IDNA/trailing-dot hostnames and reject blocked or non-standard IP forms."""
    del require_https
    hostname = raw_hostname.strip().lower().rstrip(".")
    if not hostname or any(c.isspace() for c in hostname):
        raise SSRFBlockedException(
            f"https://{raw_hostname}", "URL hostname is missing or malformed."
        )

    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith((".internal", ".local", ".localhost")):
        raise SSRFBlockedException(
            f"https://{hostname}", f"Forbidden internal hostname '{hostname}'."
        )

    # Reject IPv6 brackets if passed raw
    stripped = hostname[1:-1] if hostname.startswith("[") and hostname.endswith("]") else hostname
    try:
        literal_ip = ipaddress.ip_address(stripped)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_forbidden_ip(literal_ip):
            raise SSRFBlockedException(
                f"https://{hostname}", "Direct IP targets private or reserved network space."
            )
        return stripped, literal_ip

    if _is_non_standard_numeric_ipv4(hostname):
        raise SSRFBlockedException(
            f"https://{hostname}", "Non-standard numeric IPv4 notation is prohibited."
        )

    try:
        ascii_host = hostname.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise SSRFBlockedException(f"https://{hostname}", "Malformed IDNA hostname.") from exc

    if ascii_host in _BLOCKED_HOSTNAMES or ascii_host.endswith(
        (".internal", ".local", ".localhost")
    ):
        raise SSRFBlockedException(
            f"https://{ascii_host}", f"Forbidden internal hostname '{ascii_host}'."
        )

    return ascii_host, None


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

    if parsed.username or parsed.password:
        raise SSRFBlockedException(url, "Embedded URL credentials are prohibited.")

    if not parsed.netloc or not parsed.hostname:
        raise SSRFBlockedException(url, "URL hostname is missing.")

    hostname, literal_ip = normalize_and_validate_host(parsed.hostname, require_https=require_https)
    if literal_ip is not None:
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
