"""
Unit Tests for SSRF-Hardened Crawler, Robots.txt, Redirect Safety, Technical/On-Page/Schema/UX
Analyzers, and Domain Ownership Verification (Prompt 36 Sections 4, 7, 8, 9).
"""

from __future__ import annotations

import httpx
import pytest

from app.core.ssrf import SSRFBlockedException
from app.modules.seo.analyzers import (
    analyze_crawl_session,
    analyze_readability,
    extract_links_from_html,
)
from app.modules.seo.crawler import CrawlConfig, canonicalize_url, crawl_website
from app.modules.seo.verification import generate_verification_challenge, verify_domain_challenge


@pytest.mark.asyncio
async def test_crawler_blocks_ssrf_and_redirect_to_private_ip() -> None:
    with pytest.raises(SSRFBlockedException):
        await crawl_website("http://127.0.0.1/admin", config=CrawlConfig(max_pages=5))

    def _redirect_to_metadata(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt") or str(request.url).endswith("/sitemap.xml"):
            return httpx.Response(404)
        return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})

    res = await crawl_website(
        "https://93.184.216.34/",
        config=CrawlConfig(max_pages=5, max_depth=1),
        transport=httpx.MockTransport(_redirect_to_metadata),
    )
    assert len(res.pages) == 0
    assert any(log.event_code == "SSRF_BLOCKED" for log in res.logs)


@pytest.mark.asyncio
async def test_crawler_respects_robots_txt_depth_limits_and_analyzes_issues() -> None:
    pages_map = {
        "https://93.184.216.34/robots.txt": httpx.Response(
            200,
            text="User-agent: *\nDisallow: /private\nCrawl-delay: 0.1\nSitemap: https://93.184.216.34/sitemap.xml\n",
            headers={"content-type": "text/plain"},
        ),
        "https://93.184.216.34/sitemap.xml": httpx.Response(
            200,
            text='<?xml version="1.0"?><urlset><url><loc>https://93.184.216.34/</loc></url></urlset>',
            headers={"content-type": "application/xml"},
        ),
        "https://93.184.216.34/": httpx.Response(
            200,
            text=(
                "<html><head><title>Short</title>"
                '<script type="application/ld+json">{invalid json}</script></head>'
                '<body><img src="/a.png" />'
                '<a href="/about">About</a><a href="/private">Private</a>'
                '<a href="/file.pdf">PDF</a></body></html>'
            ),
            headers={"content-type": "text/html"},
        ),
        "https://93.184.216.34/about": httpx.Response(
            200,
            text=(
                '<html lang="en"><head><title>About Our Enterprise Platform</title>'
                '<meta name="description" content="Learn about our enterprise marketing platform." />'
                '<meta name="viewport" content="width=device-width, initial-scale=1" />'
                '<link rel="canonical" href="https://93.184.216.34/about" />'
                '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization"}</script></head>'
                '<body><h1>About</h1><a href="/deep">Deep</a></body></html>'
            ),
            headers={"content-type": "text/html"},
        ),
        "https://93.184.216.34/private": httpx.Response(
            200, text="<html><body>Secret</body></html>"
        ),
        "https://93.184.216.34/file.pdf": httpx.Response(
            200, content=b"%PDF-1.4", headers={"content-type": "application/pdf"}
        ),
        "https://93.184.216.34/deep": httpx.Response(200, text="<html><body>Deep</body></html>"),
    }

    crawl = await crawl_website(
        "https://93.184.216.34/",
        config=CrawlConfig(max_pages=10, max_depth=1, respect_robots_txt=True),
        transport=httpx.MockTransport(lambda req: pages_map.get(str(req.url), httpx.Response(404))),
        extract_links_fn=extract_links_from_html,
    )
    assert crawl.robots_txt_present is True
    assert crawl.sitemap_present is True
    crawled_urls = {p.final_url for p in crawl.pages}
    assert "https://93.184.216.34/" in crawled_urls
    assert "https://93.184.216.34/about" in crawled_urls
    assert "https://93.184.216.34/private" not in crawled_urls
    assert "https://93.184.216.34/deep" not in crawled_urls  # depth 2 > max_depth 1

    analysis = analyze_crawl_session(crawl, target_keywords=["enterprise"])
    codes = {i.rule_code for i in analysis.issues}
    assert "MISSING_H1" in codes
    assert "IMAGE_ALT_MISSING" in codes
    assert "INVALID_JSON_LD" in codes
    assert "VIEWPORT_META_MISSING" in codes
    assert 0 <= analysis.overall_score <= 100


@pytest.mark.asyncio
async def test_domain_verification_methods() -> None:
    token, target, val = generate_verification_challenge(
        domain_name="93.184.216.34", method="DNS_TXT"
    )
    ok_dns, err_dns, _ = await verify_domain_challenge(
        domain_name="93.184.216.34",
        method="DNS_TXT",
        challenge_token=token,
        expected_target=target,
        expected_value=val,
        dns_txt_resolver=lambda _host: [val],
    )
    assert ok_dns is True and err_dns is None

    fail_dns, err_fail, _ = await verify_domain_challenge(
        domain_name="93.184.216.34",
        method="DNS_TXT",
        challenge_token=token,
        expected_target=target,
        expected_value=val,
        dns_txt_resolver=lambda _host: ["v=spf1 ~all"],
    )
    assert fail_dns is False and err_fail is not None

    m_token, m_target, m_val = generate_verification_challenge(
        domain_name="93.184.216.34", method="META_TAG"
    )
    ok_meta, _, _ = await verify_domain_challenge(
        domain_name="93.184.216.34",
        method="META_TAG",
        challenge_token=m_token,
        expected_target=m_target,
        expected_value=m_val,
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, text=f"<html><head>{m_val}</head></html>")
        ),
    )
    assert ok_meta is True


def test_url_canonicalization_and_readability() -> None:
    assert canonicalize_url("HTTPS://Example.COM/blog/") == "https://example.com/blog"
    r = analyze_readability("Short clear sentence. Another clean sentence for SEO readers.")
    assert r["word_count"] == 9
    assert r["sentence_count"] == 2
