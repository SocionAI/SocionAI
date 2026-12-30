"""SEC-004 Connection-Time IP-Pinned HTTP Transport & Clients.

Uses documented public `httpx` (0.28.1) and `httpcore` (1.0.9) transport/network
backend interfaces (`httpcore.AsyncNetworkBackend`, `httpcore.NetworkBackend`,
`httpcore.AsyncConnectionPool`, `httpcore.ConnectionPool`,
`httpx.AsyncBaseTransport`, `httpx.BaseTransport`) to:
1. Resolve & validate DNS asynchronously (no event-loop blocking) immediately
   before TCP connect.
2. Reject the entire request if ANY returned A/AAAA record is private/reserved/metadata.
3. Pin the TCP socket to validated public IP(s) (with fallback ONLY within the
   already-validated IP list, never re-resolving DNS).
4. Preserve TLS SNI and X.509 certificate hostname verification against the
   original hostname.
5. Disable `trust_env` (ignore HTTP_PROXY/HTTPS_PROXY), reject explicit `proxy`
   arguments, disable `follow_redirects` by default, and disable keepalive
   connection-pool reuse (`max_keepalive_connections=0`) for untrusted URLs.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
import ssl
import typing
from urllib.parse import urljoin, urlparse

import httpcore
import httpx

from app.core.ssrf import (
    SSRFBlockedException,
    normalize_and_validate_host,
    validate_ip_address,
)

# Pinned library compatibility guard
SUPPORTED_HTTPX_PREFIXES = ("0.28.", "0.29.")
SUPPORTED_HTTPCORE_PREFIX = "1.0."


def _validate_resolved_addrinfos(
    hostname: str,
    addr_infos: list[tuple[typing.Any, ...]],
) -> list[str]:
    if not addr_infos:
        raise SSRFBlockedException(
            f"https://{hostname}", f"No DNS records returned for '{hostname}'."
        )

    validated_ips: list[str] = []
    seen: set[str] = set()
    for _, _, _, _, sockaddr in addr_infos:
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        ip_obj = ipaddress.ip_address(raw_ip)
        validate_ip_address(ip_obj, hostname)
        norm_ip = str(ip_obj)
        if norm_ip not in seen:
            seen.add(norm_ip)
            validated_ips.append(norm_ip)
    return validated_ips


async def resolve_and_validate_ips_async(
    host: str,
    port: int,
    *,
    require_https: bool = False,
) -> list[str]:
    """Non-blocking async DNS resolution + all-record public IP validation."""
    norm_host, literal_ip = normalize_and_validate_host(host, require_https=require_https)
    if literal_ip is not None:
        return [str(literal_ip)]

    loop = asyncio.get_running_loop()
    try:
        addr_infos = await loop.getaddrinfo(norm_host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise SSRFBlockedException(
            f"https://{norm_host}", f"DNS resolution failed for '{norm_host}'."
        ) from exc

    return _validate_resolved_addrinfos(norm_host, addr_infos)


def resolve_and_validate_ips_sync(
    host: str,
    port: int,
    *,
    require_https: bool = False,
) -> list[str]:
    """Sync DNS resolution + all-record public IP validation."""
    norm_host, literal_ip = normalize_and_validate_host(host, require_https=require_https)
    if literal_ip is not None:
        return [str(literal_ip)]

    try:
        addr_infos = socket.getaddrinfo(norm_host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise SSRFBlockedException(
            f"https://{norm_host}", f"DNS resolution failed for '{norm_host}'."
        ) from exc

    return _validate_resolved_addrinfos(norm_host, addr_infos)


class SafeAsyncNetworkBackend(httpcore.AsyncNetworkBackend):
    """AsyncNetworkBackend that resolves DNS once, validates all IPs, and pins TCP connect."""

    def __init__(
        self,
        *,
        require_https: bool = False,
        inner: httpcore.AsyncNetworkBackend | None = None,
    ) -> None:
        self._require_https = require_https
        self._inner = inner or httpcore.AnyIOBackend()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: typing.Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        validated_ips = await resolve_and_validate_ips_async(
            host, port, require_https=self._require_https
        )
        last_exc: Exception | None = None
        for ip_addr in validated_ips:
            try:
                return await self._inner.connect_tcp(
                    ip_addr,
                    port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except (OSError, httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last_exc = exc
                continue
        if last_exc is not None:
            raise last_exc
        raise httpcore.ConnectError(f"No validated IP addresses available for '{host}'.")

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: typing.Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        raise SSRFBlockedException(
            "unix://", "Unix domain sockets are prohibited for outbound HTTP."
        )

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


class SafeSyncNetworkBackend(httpcore.NetworkBackend):
    """Sync NetworkBackend that resolves DNS once, validates all IPs, and pins TCP connect."""

    def __init__(
        self,
        *,
        require_https: bool = False,
        inner: httpcore.NetworkBackend | None = None,
    ) -> None:
        self._require_https = require_https
        self._inner = inner or httpcore.SyncBackend()

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: typing.Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.NetworkStream:
        validated_ips = resolve_and_validate_ips_sync(host, port, require_https=self._require_https)
        last_exc: Exception | None = None
        for ip_addr in validated_ips:
            try:
                return self._inner.connect_tcp(
                    ip_addr,
                    port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except (OSError, httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last_exc = exc
                continue
        if last_exc is not None:
            raise last_exc
        raise httpcore.ConnectError(f"No validated IP addresses available for '{host}'.")

    def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: typing.Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.NetworkStream:
        raise SSRFBlockedException(
            "unix://", "Unix domain sockets are prohibited for outbound HTTP."
        )

    def sleep(self, seconds: float) -> None:
        self._inner.sleep(seconds)


class _AsyncCoreStream(httpx.AsyncByteStream):
    def __init__(self, core_stream: typing.Any) -> None:
        self._core_stream = core_stream

    async def __aiter__(self) -> typing.AsyncIterator[bytes]:
        async for chunk in self._core_stream:
            yield chunk

    async def aclose(self) -> None:
        await self._core_stream.aclose()


class _SyncCoreStream(httpx.SyncByteStream):
    def __init__(self, core_stream: typing.Any) -> None:
        self._core_stream = core_stream

    def __iter__(self) -> typing.Iterator[bytes]:
        for chunk in self._core_stream:
            yield chunk

    def close(self) -> None:
        self._core_stream.close()


class SafeAsyncTransport(httpx.AsyncBaseTransport):
    """Public httpx.AsyncBaseTransport backed by SafeAsyncNetworkBackend & isolated pool."""

    def __init__(
        self,
        *,
        verify: ssl.SSLContext | str | bool = True,
        require_https: bool = False,
        network_backend: httpcore.AsyncNetworkBackend | None = None,
        retries: int = 0,
    ) -> None:
        if verify is False:
            raise ValueError("Disabling TLS verification is prohibited on SafeAsyncTransport.")
        self._require_https = require_https
        ssl_context = httpx.create_ssl_context(verify=verify)
        backend = network_backend or SafeAsyncNetworkBackend(require_https=require_https)
        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=ssl_context,
            max_connections=20,
            max_keepalive_connections=0,
            keepalive_expiry=0.0,
            retries=retries,
            network_backend=backend,
        )

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if self._require_https and request.url.scheme.lower() != "https":
            raise SSRFBlockedException(
                str(request.url), "HTTPS is required for this outbound request."
            )
        if request.url.username or request.url.password:
            raise SSRFBlockedException(str(request.url), "Embedded URL credentials are prohibited.")

        core_req = httpcore.Request(
            method=request.method,
            url=httpcore.URL(
                scheme=request.url.raw_scheme,
                host=request.url.raw_host,
                port=request.url.port,
                target=request.url.raw_path,
            ),
            headers=request.headers.raw,
            content=request.stream,
            extensions=request.extensions,
        )
        core_resp = await self._pool.handle_async_request(core_req)
        return httpx.Response(
            status_code=core_resp.status,
            headers=core_resp.headers,
            stream=_AsyncCoreStream(core_resp.stream),
            extensions=core_resp.extensions,
        )

    async def aclose(self) -> None:
        await self._pool.aclose()


class SafeSyncTransport(httpx.BaseTransport):
    """Public httpx.BaseTransport backed by SafeSyncNetworkBackend & isolated pool."""

    def __init__(
        self,
        *,
        verify: ssl.SSLContext | str | bool = True,
        require_https: bool = False,
        network_backend: httpcore.NetworkBackend | None = None,
        retries: int = 0,
    ) -> None:
        if verify is False:
            raise ValueError("Disabling TLS verification is prohibited on SafeSyncTransport.")
        self._require_https = require_https
        ssl_context = httpx.create_ssl_context(verify=verify)
        backend = network_backend or SafeSyncNetworkBackend(require_https=require_https)
        self._pool = httpcore.ConnectionPool(
            ssl_context=ssl_context,
            max_connections=20,
            max_keepalive_connections=0,
            keepalive_expiry=0.0,
            retries=retries,
            network_backend=backend,
        )

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if self._require_https and request.url.scheme.lower() != "https":
            raise SSRFBlockedException(
                str(request.url), "HTTPS is required for this outbound request."
            )
        if request.url.username or request.url.password:
            raise SSRFBlockedException(str(request.url), "Embedded URL credentials are prohibited.")

        core_req = httpcore.Request(
            method=request.method,
            url=httpcore.URL(
                scheme=request.url.raw_scheme,
                host=request.url.raw_host,
                port=request.url.port,
                target=request.url.raw_path,
            ),
            headers=request.headers.raw,
            content=request.stream,
            extensions=request.extensions,
        )
        core_resp = self._pool.handle_request(core_req)
        return httpx.Response(
            status_code=core_resp.status,
            headers=core_resp.headers,
            stream=_SyncCoreStream(core_resp.stream),
            extensions=core_resp.extensions,
        )

    def close(self) -> None:
        self._pool.close()


def create_safe_async_client(
    *,
    timeout: float = 10.0,
    require_https: bool = False,
    verify: ssl.SSLContext | str | bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
    **kwargs: typing.Any,
) -> httpx.AsyncClient:
    """Create an httpx.AsyncClient hardened against SSRF, proxy bypass, and pool reuse."""
    for forbidden in ("proxy", "proxies", "mounts"):
        if forbidden in kwargs and kwargs[forbidden] is not None:
            raise ValueError(f"Explicit '{forbidden}' is prohibited on safe outbound HTTP clients.")
    kwargs.pop("proxy", None)
    kwargs.pop("proxies", None)
    kwargs.pop("mounts", None)
    kwargs["trust_env"] = False
    kwargs["follow_redirects"] = False

    eff_transport = transport or SafeAsyncTransport(verify=verify, require_https=require_https)
    return httpx.AsyncClient(timeout=timeout, transport=eff_transport, **kwargs)


def create_safe_sync_client(
    *,
    timeout: float = 10.0,
    require_https: bool = False,
    verify: ssl.SSLContext | str | bool = True,
    transport: httpx.BaseTransport | None = None,
    **kwargs: typing.Any,
) -> httpx.Client:
    """Create a sync httpx.Client hardened against SSRF, proxy bypass, and pool reuse."""
    for forbidden in ("proxy", "proxies", "mounts"):
        if forbidden in kwargs and kwargs[forbidden] is not None:
            raise ValueError(f"Explicit '{forbidden}' is prohibited on safe outbound HTTP clients.")
    kwargs.pop("proxy", None)
    kwargs.pop("proxies", None)
    kwargs.pop("mounts", None)
    kwargs["trust_env"] = False
    kwargs["follow_redirects"] = False

    eff_transport = transport or SafeSyncTransport(verify=verify, require_https=require_https)
    return httpx.Client(timeout=timeout, transport=eff_transport, **kwargs)


async def safe_request_with_redirects(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    max_redirects: int = 5,
    require_https: bool = False,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    """Execute an async request with hop-by-hop redirect validation."""
    current = url
    for _ in range(max_redirects + 1):
        parsed = urlparse(current)
        scheme = parsed.scheme.lower()
        allowed = {"https"} if require_https else {"https", "http"}
        if scheme not in allowed or not parsed.hostname:
            raise SSRFBlockedException(
                current, f"Unsupported or malformed redirect URL '{current}'."
            )
        normalize_and_validate_host(parsed.hostname, require_https=require_https)

        resp = await client.request(method, current, headers=headers, follow_redirects=False)
        if resp.status_code in (301, 302, 303, 307, 308):
            location = resp.headers.get("location")
            if not location:
                return resp
            current = urljoin(current, location)
            continue
        return resp
    raise SSRFBlockedException(current, f"Exceeded maximum redirect hops ({max_redirects}).")
