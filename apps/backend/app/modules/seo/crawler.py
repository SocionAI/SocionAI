"""
Controlled, SSRF-Hardened Async Website Crawler (Prompt 36 Sections 7 & 8).

Enforces:
- `app.core.ssrf.validate_external_url` on seed URL and EVERY redirect hop
- `robots.txt` parsing (`urllib.robotparser`) and `Crawl-delay` honoring
- Configurable limits: max_pages, max_depth, request_timeout, max_response_bytes, rate limit
- Loop/duplicate URL canonicalization, content-type validation, and auth-wall skipping
- Optional injectable `httpx.AsyncBaseTransport` or deterministic fixture map for tests
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx

from app.core.ssrf import SSRFBlockedException, validate_external_url


@dataclass(frozen=True)
class CrawlConfig:
    max_pages: int = 25
    max_depth: int = 3
    requests_per_second: float = 2.0
    timeout_seconds: float = 10.0
    max_response_bytes: int = 2_097_152
    respect_robots_txt: bool = True
    max_redirects: int = 5
    user_agent: str = "DAMCO-GBS-SEO-Auditor/1.0"


@dataclass
class CrawledPage:
    url: str
    final_url: str
    status_code: int
    depth: int
    response_time_ms: int
    content_type: str
    html: str
    redirect_chain: list[str] = field(default_factory=list)
    headers: dict[str, str] = field(default_factory=dict)


@dataclass
class CrawlLogEntry:
    level: str
    event_code: str
    target_url: str | None
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class CrawlSessionResult:
    seed_url: str
    pages: list[CrawledPage]
    logs: list[CrawlLogEntry]
    robots_txt_present: bool
    sitemap_present: bool
    sitemap_urls: list[str]
    pages_skipped: int
    https_enforced: bool


def canonicalize_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def _is_login_or_auth_wall(url: str, status_code: int, html: str) -> bool:
    if status_code in (401, 403, 407):
        return True
    low_url = url.lower()
    if any(seg in low_url for seg in ("/login", "/signin", "/sign-in", "/oauth/", "/sso/")):
        return True
    if status_code == 200 and 'type="password"' in html.lower() and "login" in low_url:
        return True
    return False


async def _safe_fetch_with_redirects(
    client: httpx.AsyncClient,
    url: str,
    config: CrawlConfig,
    logs: list[CrawlLogEntry],
) -> tuple[httpx.Response | None, str, list[str]]:
    current = url
    chain: list[str] = []
    for _hop in range(config.max_redirects + 1):
        try:
            await validate_external_url(current, require_https=False, resolve_dns=True)
        except SSRFBlockedException as exc:
            logs.append(
                CrawlLogEntry(
                    level="WARNING",
                    event_code="SSRF_BLOCKED",
                    target_url=current,
                    message=exc.message,
                )
            )
            return None, current, chain

        resp = await client.get(
            current,
            headers={
                "User-Agent": config.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.5",
            },
            follow_redirects=False,
        )
        if resp.status_code in (301, 302, 303, 307, 308):
            loc = resp.headers.get("location")
            if not loc:
                return resp, current, chain
            next_url = canonicalize_url(urljoin(current, loc))
            if next_url in chain or next_url == current:
                logs.append(
                    CrawlLogEntry(
                        level="WARNING",
                        event_code="REDIRECT_LOOP",
                        target_url=next_url,
                        message="Redirect loop detected and aborted.",
                    )
                )
                return None, current, chain
            chain.append(current)
            current = next_url
            continue
        return resp, current, chain

    logs.append(
        CrawlLogEntry(
            level="WARNING",
            event_code="MAX_REDIRECTS_EXCEEDED",
            target_url=current,
            message=f"Exceeded maximum redirects ({config.max_redirects}).",
        )
    )
    return None, current, chain


async def crawl_website(
    seed_url: str,
    *,
    config: CrawlConfig,
    transport: httpx.AsyncBaseTransport | None = None,
    extract_links_fn: Any = None,
) -> CrawlSessionResult:
    """
    Bounded BFS website crawler respecting robots.txt, crawl-delay, SSRF, depth,
    rate limits, content-types, and response size ceilings.
    """
    logs: list[CrawlLogEntry] = []
    normalized_seed = canonicalize_url(seed_url)
    parsed_seed = urlparse(normalized_seed)
    seed_host = (parsed_seed.hostname or "").lower()

    await validate_external_url(normalized_seed, require_https=False, resolve_dns=True)

    client_kwargs: dict[str, Any] = {"timeout": config.timeout_seconds}
    if transport is not None:
        client_kwargs["transport"] = transport

    pages: list[CrawledPage] = []
    visited: set[str] = set()
    queue: deque[tuple[str, int]] = deque([(normalized_seed, 0)])
    pages_skipped = 0
    robots_present = False
    sitemap_present = False
    sitemap_urls: list[str] = []
    robot_parser = RobotFileParser()
    effective_delay = 1.0 / max(float(config.requests_per_second), 0.2)

    async with httpx.AsyncClient(**client_kwargs) as client:
        # 1. Fetch robots.txt safely
        robots_url = f"{parsed_seed.scheme}://{parsed_seed.netloc}/robots.txt"
        try:
            r_resp, _rf, _rc = await _safe_fetch_with_redirects(client, robots_url, config, logs)
            if r_resp is not None and r_resp.status_code == 200 and len(r_resp.content) <= 262_144:
                robots_present = True
                robots_text = r_resp.text
                robot_parser.parse(robots_text.splitlines())
                c_delay = robot_parser.crawl_delay(config.user_agent) or robot_parser.crawl_delay(
                    "*"
                )
                if isinstance(c_delay, (int, float)) and c_delay > 0:
                    effective_delay = max(effective_delay, min(float(c_delay), 5.0))
                for line in robots_text.splitlines():
                    if line.lower().startswith("sitemap:"):
                        sm = line.split(":", 1)[1].strip()
                        if sm:
                            sitemap_urls.append(sm)
                logs.append(
                    CrawlLogEntry("INFO", "ROBOTS_TXT_FETCHED", robots_url, "robots.txt parsed.")
                )
        except Exception as exc:
            logs.append(
                CrawlLogEntry(
                    "WARNING", "ROBOTS_TXT_ERROR", robots_url, f"robots.txt check failed: {exc}"
                )
            )

        # 2. Check sitemap.xml safely
        candidate_sitemaps = sitemap_urls or [
            f"{parsed_seed.scheme}://{parsed_seed.netloc}/sitemap.xml"
        ]
        for sm_url in candidate_sitemaps[:2]:
            try:
                s_resp, _sf, _sc = await _safe_fetch_with_redirects(client, sm_url, config, logs)
                if (
                    s_resp is not None
                    and s_resp.status_code == 200
                    and "<urlset" in s_resp.text.lower()
                    or (
                        s_resp is not None
                        and s_resp.status_code == 200
                        and "<sitemapindex" in s_resp.text.lower()
                    )
                ):
                    sitemap_present = True
                    if sm_url not in sitemap_urls:
                        sitemap_urls.append(sm_url)
                    logs.append(
                        CrawlLogEntry("INFO", "SITEMAP_FETCHED", sm_url, "XML sitemap discovered.")
                    )
                    break
            except Exception:
                pass

        last_req_ts = 0.0
        while queue and len(pages) < config.max_pages:
            target_url, depth = queue.popleft()
            canon = canonicalize_url(target_url)
            if canon in visited:
                continue
            visited.add(canon)

            if depth > config.max_depth:
                pages_skipped += 1
                continue

            if (
                config.respect_robots_txt
                and robots_present
                and not robot_parser.can_fetch(config.user_agent, canon)
            ):
                pages_skipped += 1
                logs.append(
                    CrawlLogEntry(
                        "INFO", "ROBOTS_DISALLOWED", canon, "Skipped per robots.txt directive."
                    )
                )
                continue

            # Rate limiting (no sleep if deterministic custom transport in tests unless delay > 0)
            now = time.monotonic()
            if transport is None and last_req_ts > 0 and (now - last_req_ts) < effective_delay:
                await asyncio.sleep(effective_delay - (now - last_req_ts))
            last_req_ts = time.monotonic()

            t0 = time.monotonic()
            try:
                resp, final_url, chain = await _safe_fetch_with_redirects(
                    client, canon, config, logs
                )
            except Exception as exc:
                pages_skipped += 1
                logs.append(
                    CrawlLogEntry(
                        "WARNING", "FETCH_FAILED", canon, f"Fetch error: {type(exc).__name__}"
                    )
                )
                continue
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            if resp is None:
                pages_skipped += 1
                continue

            if len(resp.content) > config.max_response_bytes:
                pages_skipped += 1
                logs.append(
                    CrawlLogEntry(
                        "WARNING",
                        "RESPONSE_SIZE_LIMIT",
                        final_url,
                        f"Skipped response exceeding {config.max_response_bytes} bytes.",
                    )
                )
                continue

            ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
            if ctype and ctype not in ("text/html", "application/xhtml+xml"):
                pages_skipped += 1
                logs.append(
                    CrawlLogEntry(
                        "INFO",
                        "UNSUPPORTED_CONTENT_TYPE",
                        final_url,
                        f"Skipped non-HTML content-type '{ctype}'.",
                    )
                )
                continue

            html_text = resp.text
            if _is_login_or_auth_wall(final_url, resp.status_code, html_text):
                pages_skipped += 1
                logs.append(
                    CrawlLogEntry(
                        "INFO",
                        "AUTH_WALL_SKIPPED",
                        final_url,
                        "Skipped login-protected or unauthorized resource.",
                    )
                )
                continue

            pages.append(
                CrawledPage(
                    url=canon,
                    final_url=canonicalize_url(final_url),
                    status_code=resp.status_code,
                    depth=depth,
                    response_time_ms=elapsed_ms,
                    content_type=ctype or "text/html",
                    html=html_text,
                    redirect_chain=chain,
                    headers={k.lower(): v for k, v in resp.headers.items()},
                )
            )
            logs.append(
                CrawlLogEntry(
                    "INFO",
                    "PAGE_CRAWLED",
                    final_url,
                    f"Crawled HTTP {resp.status_code} ({elapsed_ms} ms) at depth {depth}.",
                )
            )

            if depth < config.max_depth and extract_links_fn is not None and resp.status_code < 400:
                for link in extract_links_fn(html_text, final_url):
                    l_parsed = urlparse(link)
                    if (l_parsed.hostname or "").lower() == seed_host and l_parsed.scheme in (
                        "http",
                        "https",
                    ):
                        l_canon = canonicalize_url(link)
                        if l_canon not in visited:
                            queue.append((l_canon, depth + 1))

    https_enforced = (
        all(urlparse(p.final_url).scheme == "https" for p in pages)
        if pages
        else (parsed_seed.scheme == "https")
    )
    return CrawlSessionResult(
        seed_url=normalized_seed,
        pages=pages,
        logs=logs,
        robots_txt_present=robots_present,
        sitemap_present=sitemap_present,
        sitemap_urls=sitemap_urls,
        pages_skipped=pages_skipped,
        https_enforced=https_enforced,
    )


async def fetch_single_landing_page(
    url: str,
    *,
    config: CrawlConfig | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> CrawledPage:
    """
    SSRF-hardened single-page HTML fetcher for Landing Page CRO analysis.
    Validates seed URL and every redirect hop, enforces size/content-type/auth-wall checks.
    """
    cfg = config or CrawlConfig(max_pages=1, max_depth=0)
    normalized = canonicalize_url(url)
    await validate_external_url(normalized, require_https=False, resolve_dns=True)

    logs: list[CrawlLogEntry] = []
    client_kwargs: dict[str, Any] = {"timeout": cfg.timeout_seconds}
    if transport is not None:
        client_kwargs["transport"] = transport

    started = time.perf_counter()
    async with httpx.AsyncClient(**client_kwargs) as client:
        resp, final_url, chain = await _safe_fetch_with_redirects(client, normalized, cfg, logs)
    elapsed_ms = int((time.perf_counter() - started) * 1000)

    if resp is None:
        ssrf_log = next((entry for entry in logs if entry.event_code == "SSRF_BLOCKED"), None)
        if ssrf_log is not None:
            raise SSRFBlockedException(ssrf_log.target_url or normalized, ssrf_log.message)
        reason = logs[-1].message if logs else "Unable to fetch target landing page."
        raise ValueError(reason)

    if resp.status_code >= 400:
        if _is_login_or_auth_wall(final_url, resp.status_code, resp.text):
            raise ValueError(
                "Target landing page is behind an authentication wall and cannot be audited."
            )
        raise ValueError(f"Target landing page returned HTTP {resp.status_code}.")

    if len(resp.content) > cfg.max_response_bytes:
        raise ValueError(
            f"Target landing page exceeds maximum response size ({cfg.max_response_bytes} bytes)."
        )

    ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if ctype and ctype not in ("text/html", "application/xhtml+xml"):
        raise ValueError(f"Target URL returned non-HTML content type '{ctype}'.")

    html_text = resp.text
    if _is_login_or_auth_wall(final_url, resp.status_code, html_text):
        raise ValueError(
            "Target landing page appears to require login and cannot be audited publicly."
        )

    return CrawledPage(
        url=normalized,
        final_url=canonicalize_url(final_url),
        status_code=resp.status_code,
        depth=0,
        response_time_ms=elapsed_ms,
        content_type=ctype or "text/html",
        html=html_text,
        redirect_chain=chain,
        headers={k.lower(): v for k, v in resp.headers.items()},
    )
