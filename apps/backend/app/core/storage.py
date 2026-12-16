"""
S3-Compatible Object Storage (Silo / MinIO) Health & AWS SigV4 Client Helper.
Uses Python standard library HMAC-SHA256 + httpx with zero extra dependencies.
"""

import hashlib
import hmac
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings

settings = get_settings()


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _get_signature_key(secret_key: str, date_stamp: str, region: str, service: str) -> bytes:
    k_date = _sign(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _sign(k_date, region)
    k_service = _sign(k_region, service)
    return _sign(k_service, "aws4_request")


def build_s3_headers(
    method: str,
    path: str,
    payload: bytes = b"",
    content_type: str = "application/octet-stream",
) -> dict[str, str]:
    """Constructs AWS Signature Version 4 headers for Silo / MinIO HTTP requests."""
    parsed = urlparse(settings.S3_ENDPOINT_URL)
    host = parsed.netloc
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(payload).hexdigest()

    canonical_headers = f"host:{host}\nx-amz-content-sha256:{payload_hash}\nx-amz-date:{amz_date}\n"
    signed_headers = "host;x-amz-content-sha256;x-amz-date"
    canonical_request = f"{method}\n{path}\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"

    credential_scope = f"{date_stamp}/{settings.S3_REGION}/s3/aws4_request"
    string_to_sign = (
        f"AWS4-HMAC-SHA256\n{amz_date}\n{credential_scope}\n"
        f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
    )
    signing_key = _get_signature_key(settings.S3_SECRET_KEY, date_stamp, settings.S3_REGION, "s3")
    signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    auth_header = (
        f"AWS4-HMAC-SHA256 Credential={settings.S3_ACCESS_KEY}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return {
        "Authorization": auth_header,
        "x-amz-date": amz_date,
        "x-amz-content-sha256": payload_hash,
        "Content-Type": content_type,
    }


async def check_storage_health() -> tuple[bool, str]:
    """Verifies S3-compatible Silo/MinIO object storage liveness."""
    url = f"{settings.S3_ENDPOINT_URL.rstrip('/')}/minio/health/live"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                return True, "Silo/MinIO S3 object storage responsive"
            return False, f"Unexpected S3 health status {resp.status_code}"
    except Exception as exc:
        detail = str(exc) if settings.DEBUG else "Object storage unavailable"
        return False, detail


async def ensure_bucket_exists(bucket: str | None = None) -> bool:
    """Ensures the configured S3 bucket exists in Silo/MinIO."""
    target_bucket = bucket or settings.S3_BUCKET_NAME
    base = settings.S3_ENDPOINT_URL.rstrip("/")
    path = f"/{target_bucket}"
    async with httpx.AsyncClient(timeout=5.0) as client:
        head_headers = build_s3_headers("HEAD", path)
        head_resp = await client.head(f"{base}{path}", headers=head_headers)
        if head_resp.status_code == 200:
            return True
        put_headers = build_s3_headers("PUT", path)
        put_resp = await client.put(f"{base}{path}", headers=put_headers)
        return put_resp.status_code in (200, 201, 409)


async def put_object(
    key: str,
    content: bytes,
    *,
    bucket: str | None = None,
    content_type: str = "application/octet-stream",
) -> int:
    """Uploads bytes to S3/MinIO and returns the HTTP status code."""
    target_bucket = bucket or settings.S3_BUCKET_NAME
    await ensure_bucket_exists(target_bucket)
    base = settings.S3_ENDPOINT_URL.rstrip("/")
    path = f"/{target_bucket}/{key.lstrip('/')}"
    async with httpx.AsyncClient(timeout=60.0) as client:
        put_headers = build_s3_headers("PUT", path, payload=content, content_type=content_type)
        put_resp = await client.put(f"{base}{path}", content=content, headers=put_headers)
        return put_resp.status_code


async def put_and_get_object(
    key: str,
    content: bytes,
    bucket: str | None = None,
    content_type: str = "text/plain",
) -> tuple[int, bytes]:
    """Uploads and fetches an object from Silo/MinIO to verify S3 round-trip."""
    target_bucket = bucket or settings.S3_BUCKET_NAME
    await ensure_bucket_exists(target_bucket)
    base = settings.S3_ENDPOINT_URL.rstrip("/")
    path = f"/{target_bucket}/{key.lstrip('/')}"
    async with httpx.AsyncClient(timeout=5.0) as client:
        put_headers = build_s3_headers("PUT", path, payload=content, content_type=content_type)
        put_resp = await client.put(f"{base}{path}", content=content, headers=put_headers)
        if put_resp.status_code not in (200, 201):
            return put_resp.status_code, put_resp.content
        get_headers = build_s3_headers("GET", path)
        get_resp = await client.get(f"{base}{path}", headers=get_headers)
        return get_resp.status_code, get_resp.content


def build_presigned_media_url(
    key: str,
    *,
    expires_in_seconds: int = 3600,
    bucket: str | None = None,
    method: str = "GET",
) -> str:
    """
    Generates an AWS SigV4 pre-signed S3/MinIO URL so external platforms (e.g., Meta containers)
    can fetch uploaded media objects cleanly without exposing credentials or streaming through API pods.
    """
    from urllib.parse import quote, urlencode

    target_bucket = bucket or settings.S3_BUCKET_NAME
    base = (settings.S3_PUBLIC_ENDPOINT_URL or settings.S3_ENDPOINT_URL).rstrip("/")
    parsed = urlparse(base)
    host = parsed.netloc
    object_path = f"/{target_bucket}/{key.lstrip('/')}"

    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    credential_scope = f"{date_stamp}/{settings.S3_REGION}/s3/aws4_request"
    query_params = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{settings.S3_ACCESS_KEY}/{credential_scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(max(60, min(604800, expires_in_seconds))),
        "X-Amz-SignedHeaders": "host",
    }
    canonical_query = urlencode(sorted(query_params.items()), quote_via=quote)
    canonical_headers = f"host:{host}\n"
    canonical_request = (
        f"{method.upper()}\n{object_path}\n{canonical_query}\n"
        f"{canonical_headers}\nhost\nUNSIGNED-PAYLOAD"
    )
    string_to_sign = (
        f"AWS4-HMAC-SHA256\n{amz_date}\n{credential_scope}\n"
        f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
    )
    signing_key = _get_signature_key(settings.S3_SECRET_KEY, date_stamp, settings.S3_REGION, "s3")
    signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{base}{object_path}?{canonical_query}&X-Amz-Signature={signature}"


async def head_object(
    key: str,
    *,
    bucket: str | None = None,
) -> tuple[bool, int, str | None]:
    """Checks S3/MinIO object existence and byte length without returning raw storage paths."""
    target_bucket = bucket or settings.S3_BUCKET_NAME
    base = settings.S3_ENDPOINT_URL.rstrip("/")
    path = f"/{target_bucket}/{key.lstrip('/')}"
    async with httpx.AsyncClient(timeout=5.0) as client:
        headers = build_s3_headers("HEAD", path)
        resp = await client.head(f"{base}{path}", headers=headers)
        if resp.status_code == 200:
            size_val = int(resp.headers.get("content-length") or 0)
            content_type = resp.headers.get("content-type")
            return True, size_val, content_type
        return False, 0, None


async def get_object_range(
    key: str,
    *,
    start_byte: int,
    end_byte: int,
    bucket: str | None = None,
) -> tuple[int, bytes]:
    """Reads an inclusive byte range from S3/MinIO for chunked streaming (e.g. YouTube resumable upload)."""
    target_bucket = bucket or settings.S3_BUCKET_NAME
    base = settings.S3_ENDPOINT_URL.rstrip("/")
    path = f"/{target_bucket}/{key.lstrip('/')}"
    async with httpx.AsyncClient(timeout=20.0) as client:
        headers = build_s3_headers("GET", path)
        headers["Range"] = f"bytes={start_byte}-{end_byte}"
        resp = await client.get(f"{base}{path}", headers=headers)
        return resp.status_code, resp.content
