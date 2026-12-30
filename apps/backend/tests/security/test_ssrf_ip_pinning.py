"""SEC-004 IP-Pinned SSRF Transport & Real-Socket TLS/Redirect Security Tests."""

from __future__ import annotations

import asyncio
import datetime
import socket
import ssl
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpcore
import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from app.core.safe_http import (
    SUPPORTED_HTTPCORE_PREFIX,
    SUPPORTED_HTTPX_PREFIXES,
    SafeAsyncNetworkBackend,
    SafeAsyncTransport,
    create_safe_async_client,
    create_safe_sync_client,
    safe_request_with_redirects,
)
from app.core.ssrf import (
    SSRFBlockedException,
    normalize_and_validate_host,
    validate_external_url_sync,
)


def _generate_self_signed_cert(hostname: str, tmp_dir: Path) -> tuple[Path, Path]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname)]), critical=False)
        .sign(key, hashes.SHA256())
    )
    cert_path = tmp_dir / f"{hostname}.crt"
    key_path = tmp_dir / f"{hostname}.key"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    return cert_path, key_path


def test_httpx_and_httpcore_versions_pinned() -> None:
    assert httpx.__version__.startswith(SUPPORTED_HTTPX_PREFIXES)
    assert httpcore.__version__.startswith(SUPPORTED_HTTPCORE_PREFIX)


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1/admin",
        "https://10.0.0.1/internal",
        "https://172.16.0.5/internal",
        "https://192.168.1.10/router",
        "https://100.64.0.1/cgnat",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/loopback",
        "http://[fe80::1]/link-local",
        "http://[fc00::1]/ula",
        "http://[fd00:ec2::254]/latest/meta-data/",
        "http://[::ffff:127.0.0.1]/mapped",
        "http://2130706433/",
        "http://0177.0.0.1/",
        "http://0x7f.0.0.1/",
        "https://user:pass@example.com/secret",
        "https://metadata.google.internal./computeMetadata/v1/",
        "ftp://example.com/file",
        "https://",
    ],
)
def test_blocks_private_metadata_and_malformed_urls(bad_url: str) -> None:
    with pytest.raises(SSRFBlockedException):
        validate_external_url_sync(bad_url, require_https=False, resolve_dns=False)


def test_idna_and_trailing_dot_normalization() -> None:
    norm, literal = normalize_and_validate_host("Bücher.example.")
    assert norm == "xn--bcher-kva.example"
    assert literal is None


@pytest.mark.asyncio
async def test_mixed_public_and_private_dns_rejected() -> None:
    mock_loop = MagicMock()
    mock_loop.getaddrinfo = AsyncMock(
        return_value=[
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]
    )
    backend = SafeAsyncNetworkBackend()
    with patch("app.core.safe_http.asyncio.get_running_loop", return_value=mock_loop):
        with pytest.raises(SSRFBlockedException):
            await backend.connect_tcp("dual.example.com", 443)


@pytest.mark.asyncio
async def test_dns_rebinding_prevented_single_lookup_and_multi_ip_fallback() -> None:
    dns_calls = 0

    async def fake_getaddrinfo(host: str, port: int, type: int = 0):
        nonlocal dns_calls
        dns_calls += 1
        if dns_calls == 1:
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.35", port)),
            ]
        # Rebound to loopback on any subsequent lookup
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

    mock_loop = MagicMock()
    mock_loop.getaddrinfo = fake_getaddrinfo

    connect_targets: list[str] = []
    fake_stream = MagicMock(spec=httpcore.AsyncNetworkStream)
    inner = MagicMock(spec=httpcore.AsyncNetworkBackend)

    async def fake_connect_tcp(host: str, port: int, **kwargs):
        connect_targets.append(host)
        if host == "93.184.216.34":
            raise OSError("Simulated primary IP unreachable")
        return fake_stream

    inner.connect_tcp = fake_connect_tcp
    backend = SafeAsyncNetworkBackend(inner=inner)

    with patch("app.core.safe_http.asyncio.get_running_loop", return_value=mock_loop):
        stream = await backend.connect_tcp("rebind.example.com", 443)

    assert stream is fake_stream
    # Only ONE DNS lookup occurred; fallback used the 2nd pre-validated IP
    assert dns_calls == 1
    assert connect_targets == ["93.184.216.34", "93.184.216.35"]


@pytest.mark.asyncio
async def test_real_tls_socket_connects_to_pinned_ip_and_verifies_original_hostname(
    tmp_path: Path,
) -> None:
    cert_path, key_path = _generate_self_signed_cert("pinned-test.example", tmp_path)
    server_ssl = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ssl.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))

    observed_sni: list[str | None] = []

    def sni_cb(sock, server_name, ctx):
        observed_sni.append(server_name)

    server_ssl.sni_callback = sni_cb

    async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read(4096)
        body = b"ok-pinned-tls"
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\nConnection: close\r\n\r\n"
            + body
        )
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle_client, "127.0.0.1", 0, ssl=server_ssl)
    port = server.sockets[0].getsockname()[1]

    client_ssl = ssl.create_default_context(cafile=str(cert_path))

    try:
        # Simulate public DNS returning 127.0.0.1 only for this local TLS socket test
        with patch(
            "app.core.safe_http.resolve_and_validate_ips_async",
            AsyncMock(return_value=["127.0.0.1"]),
        ):
            transport = SafeAsyncTransport(verify=client_ssl, require_https=True)
            async with create_safe_async_client(timeout=5.0, transport=transport) as client:
                resp = await client.get(f"https://pinned-test.example:{port}/hello")
                assert resp.status_code == 200
                assert resp.text == "ok-pinned-tls"
                assert observed_sni == ["pinned-test.example"]

            # Hostname mismatch must fail TLS certificate verification
            transport_bad = SafeAsyncTransport(verify=client_ssl, require_https=True)
            async with create_safe_async_client(timeout=5.0, transport=transport_bad) as client_bad:
                with pytest.raises(
                    (httpx.ConnectError, httpcore.ConnectError, ssl.SSLCertVerificationError)
                ):
                    await client_bad.get(f"https://wrong-host.example:{port}/hello")
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_real_http_redirect_chain_to_metadata_blocked() -> None:
    async def handle_redirect(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read(4096)
        writer.write(
            b"HTTP/1.1 302 Found\r\nLocation: http://169.254.169.254/latest/meta-data/\r\nContent-Length: 0\r\n\r\n"
        )
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle_redirect, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]

    try:
        with patch(
            "app.core.safe_http.resolve_and_validate_ips_async",
            AsyncMock(return_value=["127.0.0.1"]),
        ):
            async with create_safe_async_client(timeout=5.0) as client:
                with pytest.raises(SSRFBlockedException):
                    await safe_request_with_redirects(
                        client, "GET", f"http://redirect-test.example:{port}/start"
                    )
    finally:
        server.close()
        await server.wait_closed()


def test_proxy_env_ignored_and_explicit_proxy_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:8888")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8888")

    sync_client = create_safe_sync_client(timeout=5.0)
    try:
        assert sync_client._trust_env is False
    finally:
        sync_client.close()

    with pytest.raises(ValueError):
        create_safe_async_client(proxy="http://127.0.0.1:8888")
    with pytest.raises(ValueError):
        create_safe_sync_client(proxies={"https://": "http://127.0.0.1:8888"})


@pytest.mark.asyncio
async def test_ipv6_multi_ip_fallback_single_dns_lookup() -> None:
    dns_calls = 0

    async def fake_getaddrinfo(host: str, port: int, type: int = 0):
        nonlocal dns_calls
        dns_calls += 1
        return [
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2606:2800:220:1::1", port, 0, 0)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2606:2800:220:1::2", port, 0, 0)),
        ]

    mock_loop = MagicMock()
    mock_loop.getaddrinfo = fake_getaddrinfo

    targets: list[str] = []
    fake_stream = MagicMock(spec=httpcore.AsyncNetworkStream)
    inner = MagicMock(spec=httpcore.AsyncNetworkBackend)

    async def fake_connect_tcp(host: str, port: int, **kwargs):
        targets.append(host)
        if host == "2606:2800:220:1::1":
            raise OSError("Simulated IPv6 primary unreachable")
        return fake_stream

    inner.connect_tcp = fake_connect_tcp
    backend = SafeAsyncNetworkBackend(inner=inner)
    with patch("app.core.safe_http.asyncio.get_running_loop", return_value=mock_loop):
        stream = await backend.connect_tcp("v6.example.com", 443)
    assert stream is fake_stream
    assert dns_calls == 1
    assert targets == ["2606:2800:220:1::1", "2606:2800:220:1::2"]


@pytest.mark.asyncio
async def test_timeout_cancellation_and_connection_cleanup() -> None:
    async def slow_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read(4096)
        await asyncio.sleep(2.0)
        writer.close()

    server = await asyncio.start_server(slow_handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]

    try:
        with patch(
            "app.core.safe_http.resolve_and_validate_ips_async",
            AsyncMock(return_value=["127.0.0.1"]),
        ):
            transport = SafeAsyncTransport()
            async with create_safe_async_client(timeout=0.15, transport=transport) as client:
                with pytest.raises((httpx.ReadTimeout, httpcore.ReadTimeout)):
                    await client.get(f"http://slow.example:{port}/wait")
            assert len(transport._pool.connections) == 0

            transport_cancel = SafeAsyncTransport()
            async with create_safe_async_client(
                timeout=5.0, transport=transport_cancel
            ) as client_c:
                task = asyncio.create_task(client_c.get(f"http://slow.example:{port}/cancel"))
                await asyncio.sleep(0.05)
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            assert len(transport_cancel._pool.connections) == 0
    finally:
        server.close()
        await server.wait_closed()
