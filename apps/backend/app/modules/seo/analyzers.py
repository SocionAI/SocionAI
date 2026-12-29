"""
Pure-Python HTML, Technical SEO, On-Page SEO, Structured Data (JSON-LD), and
Accessibility/UX Analyzers (Prompt 36 Sections 7, 9 & 14).

Computes transparent SocionAI Heuristic Site Health Scores (never presented as official
Google ranking scores) and extracts deduplicated issues and recommendations.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

from app.modules.seo.crawler import CrawlSessionResult


@dataclass
class ParsedHtmlSignals:
    lang: str | None = None
    title: str | None = None
    meta_description: str | None = None
    robots_meta: str | None = None
    canonical_url: str | None = None
    has_viewport_meta: bool = False
    open_graph: dict[str, str] = field(default_factory=dict)
    twitter_card: dict[str, str] = field(default_factory=dict)
    headings: dict[str, list[str]] = field(
        default_factory=lambda: {"h1": [], "h2": [], "h3": [], "h4": [], "h5": [], "h6": []}
    )
    heading_order: list[int] = field(default_factory=list)
    images_total: int = 0
    images_missing_alt: int = 0
    links: list[tuple[str, str]] = field(default_factory=list)
    json_ld_blocks: list[Any] = field(default_factory=list)
    invalid_json_ld_count: int = 0
    word_count: int = 0
    body_text: str = ""


class _SeoHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.signals = ParsedHtmlSignals()
        self._in_title = False
        self._title_buf: list[str] = []
        self._active_heading: str | None = None
        self._heading_buf: list[str] = []
        self._in_link = False
        self._link_href: str | None = None
        self._link_buf: list[str] = []
        self._in_json_ld = False
        self._json_ld_buf: list[str] = []
        self._in_skip_text = False
        self._body_tokens: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "html" and attr_map.get("lang"):
            self.signals.lang = attr_map["lang"].strip()
        elif t == "title":
            self._in_title = True
            self._title_buf = []
        elif t == "meta":
            name = attr_map.get("name", "").strip().lower()
            prop = attr_map.get("property", "").strip().lower()
            content = attr_map.get("content", "").strip()
            if name == "description":
                self.signals.meta_description = content
            elif name == "robots":
                self.signals.robots_meta = content.lower()
            elif name == "viewport":
                self.signals.has_viewport_meta = bool(content)
            elif prop.startswith("og:"):
                self.signals.open_graph[prop] = content
            elif name.startswith("twitter:") or prop.startswith("twitter:"):
                self.signals.twitter_card[name or prop] = content
        elif t == "link":
            rel = attr_map.get("rel", "").strip().lower()
            href = attr_map.get("href", "").strip()
            if "canonical" in rel.split() and href:
                self.signals.canonical_url = href
        elif t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._active_heading = t
            self._heading_buf = []
            self.signals.heading_order.append(int(t[1]))
        elif t == "img":
            self.signals.images_total += 1
            if not attr_map.get("alt", "").strip():
                self.signals.images_missing_alt += 1
        elif t == "a":
            href = attr_map.get("href", "").strip()
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                self._in_link = True
                self._link_href = href
                self._link_buf = []
        elif t == "script":
            stype = attr_map.get("type", "").strip().lower()
            if stype == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_buf = []
            else:
                self._in_skip_text = True
        elif t in ("style", "noscript"):
            self._in_skip_text = True

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title" and self._in_title:
            self._in_title = False
            self.signals.title = " ".join("".join(self._title_buf).split()) or None
        elif self._active_heading == t:
            txt = " ".join("".join(self._heading_buf).split())
            self.signals.headings[t].append(txt)
            self._active_heading = None
        elif t == "a" and self._in_link:
            self._in_link = False
            if self._link_href:
                anchor = " ".join("".join(self._link_buf).split())
                self.signals.links.append((self._link_href, anchor))
            self._link_href = None
        elif t == "script":
            if self._in_json_ld:
                self._in_json_ld = False
                raw = "".join(self._json_ld_buf).strip()
                if raw:
                    try:
                        self.signals.json_ld_blocks.append(json.loads(raw))
                    except Exception:
                        self.signals.invalid_json_ld_count += 1
            self._in_skip_text = False
        elif t in ("style", "noscript"):
            self._in_skip_text = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_buf.append(data)
        elif self._active_heading:
            self._heading_buf.append(data)
        if self._in_link:
            self._link_buf.append(data)
        if self._in_json_ld:
            self._json_ld_buf.append(data)
        elif not self._in_skip_text and not self._in_title:
            cleaned = data.strip()
            if cleaned:
                self._body_tokens.append(cleaned)

    def finalize(self) -> ParsedHtmlSignals:
        text = " ".join(self._body_tokens)
        words = re.findall(r"\b\w+\b", text)
        self.signals.body_text = text[:10000]
        self.signals.word_count = len(words)
        return self.signals


def parse_html_signals(html: str) -> ParsedHtmlSignals:
    parser = _SeoHtmlParser()
    parser.feed(html or "")
    parser.close()
    return parser.finalize()


def extract_links_from_html(html: str, base_url: str) -> list[str]:
    signals = parse_html_signals(html)
    return [urljoin(base_url, href) for href, _anchor in signals.links]


def _extract_schema_types(blocks: list[Any]) -> list[str]:
    types: list[str] = []
    for block in blocks:
        if isinstance(block, dict):
            t = block.get("@type")
            if isinstance(t, str) and t not in types:
                types.append(t)
            elif isinstance(t, list):
                for item in t:
                    if isinstance(item, str) and item not in types:
                        types.append(item)
            for node in block.get("@graph", []) if isinstance(block.get("@graph"), list) else []:
                if isinstance(node, dict) and isinstance(node.get("@type"), str):
                    if node["@type"] not in types:
                        types.append(node["@type"])
        elif isinstance(block, list):
            for item in _extract_schema_types(block):
                if item not in types:
                    types.append(item)
    return types


def _fingerprint(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


@dataclass
class DetectedSeoIssue:
    category: str
    severity: str
    rule_code: str
    title: str
    description: str
    affected_url: str
    recommended_fix: str
    dedup_fingerprint: str
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class AnalyzedPageRecord:
    page_url: str
    canonical_url: str | None
    status_code: int
    response_time_ms: int
    crawl_depth: int
    content_type: str
    title: str | None
    meta_description: str | None
    h1_count: int
    word_count: int
    images_total: int
    images_missing_alt: int
    internal_links_count: int
    external_links_count: int
    is_indexable: bool
    has_viewport_meta: bool
    open_graph: dict[str, str]
    twitter_card: dict[str, str]
    structured_data_types: list[str]
    analysis: dict[str, Any]


@dataclass
class SiteAuditAnalysis:
    overall_score: int
    technical_score: int
    on_page_score: int
    structured_data_score: int
    accessibility_ux_score: int
    pages: list[AnalyzedPageRecord]
    issues: list[DetectedSeoIssue]
    summary: dict[str, Any]


def analyze_crawl_session(
    crawl: CrawlSessionResult, *, target_keywords: list[str] | None = None
) -> SiteAuditAnalysis:
    """Evaluates crawled pages across Technical, On-Page, Structured Data & Accessibility/UX."""
    seed_host = (urlparse(crawl.seed_url).hostname or "").lower()
    issues: list[DetectedSeoIssue] = []
    analyzed_pages: list[AnalyzedPageRecord] = []

    title_map: dict[str, list[str]] = {}
    desc_map: dict[str, list[str]] = {}

    if not crawl.https_enforced:
        issues.append(
            DetectedSeoIssue(
                category="TECHNICAL",
                severity="CRITICAL",
                rule_code="HTTPS_NOT_ENFORCED",
                title="HTTPS not enforced across crawled URLs",
                description="One or more crawled URLs resolved over insecure HTTP.",
                affected_url=crawl.seed_url,
                recommended_fix="Configure permanent 301 HTTPS redirects and HSTS headers.",
                dedup_fingerprint=_fingerprint("HTTPS_NOT_ENFORCED", crawl.seed_url),
            )
        )
    if not crawl.robots_txt_present:
        issues.append(
            DetectedSeoIssue(
                category="TECHNICAL",
                severity="MEDIUM",
                rule_code="ROBOTS_TXT_MISSING",
                title="robots.txt file missing or unreachable",
                description="Search crawlers could not retrieve /robots.txt.",
                affected_url=f"{urlparse(crawl.seed_url).scheme}://{urlparse(crawl.seed_url).netloc}/robots.txt",
                recommended_fix="Publish a valid /robots.txt referencing your XML sitemap.",
                dedup_fingerprint=_fingerprint("ROBOTS_TXT_MISSING", seed_host),
            )
        )
    if not crawl.sitemap_present:
        issues.append(
            DetectedSeoIssue(
                category="TECHNICAL",
                severity="MEDIUM",
                rule_code="XML_SITEMAP_MISSING",
                title="XML Sitemap missing or unreachable",
                description="No valid XML sitemap was discovered at /sitemap.xml or in robots.txt.",
                affected_url=f"{urlparse(crawl.seed_url).scheme}://{urlparse(crawl.seed_url).netloc}/sitemap.xml",
                recommended_fix="Generate and submit an XML sitemap in Google Search Console.",
                dedup_fingerprint=_fingerprint("XML_SITEMAP_MISSING", seed_host),
            )
        )

    for page in crawl.pages:
        sig = parse_html_signals(page.html)
        internal_links = 0
        external_links = 0
        for href, _anchor in sig.links:
            abs_href = urljoin(page.final_url, href)
            if (urlparse(abs_href).hostname or "").lower() == seed_host:
                internal_links += 1
            else:
                external_links += 1

        schema_types = _extract_schema_types(sig.json_ld_blocks)
        is_indexable = not (
            (sig.robots_meta and "noindex" in sig.robots_meta)
            or "noindex" in (page.headers.get("x-robots-tag") or "").lower()
        )

        # Track duplicates
        if sig.title:
            title_map.setdefault(sig.title.lower(), []).append(page.final_url)
        if sig.meta_description:
            desc_map.setdefault(sig.meta_description.lower(), []).append(page.final_url)

        # Technical checks
        if page.status_code >= 400:
            issues.append(
                DetectedSeoIssue(
                    category="TECHNICAL",
                    severity="CRITICAL" if page.status_code >= 500 else "HIGH",
                    rule_code="HTTP_ERROR_STATUS",
                    title=f"HTTP {page.status_code} response detected",
                    description=f"Crawled URL returned HTTP status {page.status_code}.",
                    affected_url=page.final_url,
                    recommended_fix="Restore the page or configure a 301 redirect to a valid canonical URL.",
                    dedup_fingerprint=_fingerprint("HTTP_ERROR_STATUS", page.final_url),
                    evidence={"status_code": page.status_code},
                )
            )
        if page.redirect_chain:
            issues.append(
                DetectedSeoIssue(
                    category="TECHNICAL",
                    severity="LOW" if len(page.redirect_chain) == 1 else "MEDIUM",
                    rule_code="REDIRECT_CHAIN",
                    title="URL redirect detected during crawl",
                    description=f"URL redirected across {len(page.redirect_chain)} hop(s).",
                    affected_url=page.url,
                    recommended_fix="Update internal links to point directly to the final canonical URL.",
                    dedup_fingerprint=_fingerprint("REDIRECT_CHAIN", page.url),
                    evidence={"hops": page.redirect_chain, "final_url": page.final_url},
                )
            )
        if page.response_time_ms > 1500:
            issues.append(
                DetectedSeoIssue(
                    category="TECHNICAL",
                    severity="MEDIUM",
                    rule_code="SLOW_PAGE_RESPONSE",
                    title="Slow server response latency",
                    description=f"Page responded in {page.response_time_ms} ms (>1500 ms threshold).",
                    affected_url=page.final_url,
                    recommended_fix="Optimize TTFB, enable page caching/CDN, and trim blocking assets.",
                    dedup_fingerprint=_fingerprint("SLOW_PAGE_RESPONSE", page.final_url),
                    evidence={"response_time_ms": page.response_time_ms},
                )
            )
        if not sig.canonical_url:
            issues.append(
                DetectedSeoIssue(
                    category="TECHNICAL",
                    severity="LOW",
                    rule_code="CANONICAL_MISSING",
                    title="Missing canonical link tag",
                    description="Page lacks a <link rel='canonical'> tag.",
                    affected_url=page.final_url,
                    recommended_fix="Add a self-referencing <link rel='canonical'> element in <head>.",
                    dedup_fingerprint=_fingerprint("CANONICAL_MISSING", page.final_url),
                )
            )

        # On-Page checks
        if not sig.title:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="HIGH",
                    rule_code="MISSING_TITLE",
                    title="Missing page <title> tag",
                    description="Page does not specify a <title> element.",
                    affected_url=page.final_url,
                    recommended_fix="Add a unique 30-60 character <title> summarizing the page and primary keyword.",
                    dedup_fingerprint=_fingerprint("MISSING_TITLE", page.final_url),
                )
            )
        elif len(sig.title) < 20 or len(sig.title) > 65:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="LOW",
                    rule_code="TITLE_LENGTH_SUBOPTIMAL",
                    title="Title length outside recommended 20-65 char range",
                    description=f"Title length is {len(sig.title)} characters.",
                    affected_url=page.final_url,
                    recommended_fix="Refine title to 30-60 characters to avoid search snippet truncation.",
                    dedup_fingerprint=_fingerprint("TITLE_LENGTH_SUBOPTIMAL", page.final_url),
                    evidence={"title": sig.title, "length": len(sig.title)},
                )
            )
        if not sig.meta_description:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="MEDIUM",
                    rule_code="MISSING_META_DESCRIPTION",
                    title="Missing meta description",
                    description="Page does not define <meta name='description'>.",
                    affected_url=page.final_url,
                    recommended_fix="Add a compelling 120-160 character meta description.",
                    dedup_fingerprint=_fingerprint("MISSING_META_DESCRIPTION", page.final_url),
                )
            )
        h1_count = len(sig.headings["h1"])
        if h1_count == 0:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="HIGH",
                    rule_code="MISSING_H1",
                    title="Missing H1 heading",
                    description="Page contains zero <h1> headings.",
                    affected_url=page.final_url,
                    recommended_fix="Include one clear <h1> heading matching the page's primary topic.",
                    dedup_fingerprint=_fingerprint("MISSING_H1", page.final_url),
                )
            )
        elif h1_count > 1:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="LOW",
                    rule_code="MULTIPLE_H1",
                    title="Multiple H1 headings detected",
                    description=f"Page has {h1_count} <h1> elements.",
                    affected_url=page.final_url,
                    recommended_fix="Consolidate to a single primary <h1> heading and use <h2>/<h3> for subsections.",
                    dedup_fingerprint=_fingerprint("MULTIPLE_H1", page.final_url),
                )
            )
        if sig.word_count < 150 and page.status_code < 400:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="LOW",
                    rule_code="THIN_CONTENT",
                    title="Low word count (<150 words)",
                    description=f"Page contains {sig.word_count} body words.",
                    affected_url=page.final_url,
                    recommended_fix="Expand useful, intent-aligned copy where appropriate for the landing page.",
                    dedup_fingerprint=_fingerprint("THIN_CONTENT", page.final_url),
                    evidence={"word_count": sig.word_count},
                )
            )
        if not sig.open_graph.get("og:title") or not sig.open_graph.get("og:description"):
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="LOW",
                    rule_code="OPEN_GRAPH_INCOMPLETE",
                    title="Incomplete Open Graph social metadata",
                    description="Missing og:title or og:description tags for social sharing previews.",
                    affected_url=page.final_url,
                    recommended_fix="Add og:title, og:description, and og:image tags in <head>.",
                    dedup_fingerprint=_fingerprint("OPEN_GRAPH_INCOMPLETE", page.final_url),
                )
            )

        # Structured Data checks
        if sig.invalid_json_ld_count > 0:
            issues.append(
                DetectedSeoIssue(
                    category="STRUCTURED_DATA",
                    severity="HIGH",
                    rule_code="INVALID_JSON_LD",
                    title="Malformed JSON-LD structured data",
                    description=f"Found {sig.invalid_json_ld_count} unparseable application/ld+json block(s).",
                    affected_url=page.final_url,
                    recommended_fix="Fix JSON syntax and validate Schema.org properties.",
                    dedup_fingerprint=_fingerprint("INVALID_JSON_LD", page.final_url),
                )
            )
        elif not schema_types:
            issues.append(
                DetectedSeoIssue(
                    category="STRUCTURED_DATA",
                    severity="LOW",
                    rule_code="STRUCTURED_DATA_MISSING",
                    title="No Schema.org JSON-LD markup detected",
                    description="Page lacks structured data (e.g. Organization, LocalBusiness, Article, FAQPage).",
                    affected_url=page.final_url,
                    recommended_fix="Add valid Schema.org JSON-LD markup relevant to the page type.",
                    dedup_fingerprint=_fingerprint("STRUCTURED_DATA_MISSING", page.final_url),
                )
            )

        # Accessibility & UX checks
        if not sig.has_viewport_meta:
            issues.append(
                DetectedSeoIssue(
                    category="ACCESSIBILITY_UX",
                    severity="HIGH",
                    rule_code="VIEWPORT_META_MISSING",
                    title="Missing mobile viewport meta tag",
                    description="Page lacks <meta name='viewport' content='width=device-width, initial-scale=1'>.",
                    affected_url=page.final_url,
                    recommended_fix="Add responsive viewport meta tag for mobile usability.",
                    dedup_fingerprint=_fingerprint("VIEWPORT_META_MISSING", page.final_url),
                )
            )
        if sig.images_missing_alt > 0:
            issues.append(
                DetectedSeoIssue(
                    category="ACCESSIBILITY_UX",
                    severity="MEDIUM",
                    rule_code="IMAGE_ALT_MISSING",
                    title="Images missing descriptive alt text",
                    description=f"{sig.images_missing_alt} of {sig.images_total} image(s) lack alt attributes.",
                    affected_url=page.final_url,
                    recommended_fix="Add concise, descriptive alt text (or empty alt='' for decorative images).",
                    dedup_fingerprint=_fingerprint("IMAGE_ALT_MISSING", page.final_url),
                    evidence={"missing_alt": sig.images_missing_alt, "total": sig.images_total},
                )
            )
        if not sig.lang:
            issues.append(
                DetectedSeoIssue(
                    category="ACCESSIBILITY_UX",
                    severity="LOW",
                    rule_code="HTML_LANG_MISSING",
                    title="Missing HTML lang attribute",
                    description="Root <html> tag lacks a lang attribute for screen readers.",
                    affected_url=page.final_url,
                    recommended_fix="Set <html lang='en'> (or the appropriate BCP-47 language code).",
                    dedup_fingerprint=_fingerprint("HTML_LANG_MISSING", page.final_url),
                )
            )

        kw_hits = {}
        if target_keywords:
            haystack = f"{sig.title or ''} {sig.meta_description or ''} {' '.join(sig.headings['h1'])} {sig.body_text}".lower()
            kw_hits = {kw: haystack.count(kw.lower()) for kw in target_keywords if kw.strip()}

        analyzed_pages.append(
            AnalyzedPageRecord(
                page_url=page.final_url,
                canonical_url=sig.canonical_url,
                status_code=page.status_code,
                response_time_ms=page.response_time_ms,
                crawl_depth=page.depth,
                content_type=page.content_type,
                title=sig.title,
                meta_description=sig.meta_description,
                h1_count=h1_count,
                word_count=sig.word_count,
                images_total=sig.images_total,
                images_missing_alt=sig.images_missing_alt,
                internal_links_count=internal_links,
                external_links_count=external_links,
                is_indexable=is_indexable,
                has_viewport_meta=sig.has_viewport_meta,
                open_graph=sig.open_graph,
                twitter_card=sig.twitter_card,
                structured_data_types=schema_types,
                analysis={
                    "headings": sig.headings,
                    "robots_meta": sig.robots_meta,
                    "lang": sig.lang,
                    "keyword_hits": kw_hits,
                    "url_readability": _check_url_readability(page.final_url),
                },
            )
        )

    # Duplicate metadata across pages
    for dup_title, urls in title_map.items():
        if len(urls) > 1:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="MEDIUM",
                    rule_code="DUPLICATE_TITLE",
                    title="Duplicate page titles across multiple URLs",
                    description=f"Title '{dup_title[:80]}' appears on {len(urls)} pages.",
                    affected_url=urls[0],
                    recommended_fix="Write unique, page-specific <title> tags for each URL.",
                    dedup_fingerprint=_fingerprint("DUPLICATE_TITLE", dup_title),
                    evidence={"urls": urls[:10]},
                )
            )
    for dup_desc, urls in desc_map.items():
        if len(urls) > 1:
            issues.append(
                DetectedSeoIssue(
                    category="ON_PAGE",
                    severity="LOW",
                    rule_code="DUPLICATE_META_DESCRIPTION",
                    title="Duplicate meta descriptions across multiple URLs",
                    description=f"Meta description appears identically on {len(urls)} pages.",
                    affected_url=urls[0],
                    recommended_fix="Customize meta descriptions per URL.",
                    dedup_fingerprint=_fingerprint("DUPLICATE_META_DESCRIPTION", dup_desc),
                    evidence={"urls": urls[:10]},
                )
            )

    def _score_for(cat: str) -> int:
        penalties = {"CRITICAL": 25, "HIGH": 15, "MEDIUM": 8, "LOW": 4, "INFO": 0}
        deduction = sum(penalties.get(i.severity, 5) for i in issues if i.category == cat)
        return max(0, min(100, 100 - deduction))

    tech = _score_for("TECHNICAL")
    on_page = _score_for("ON_PAGE")
    sdata = _score_for("STRUCTURED_DATA")
    a11y = _score_for("ACCESSIBILITY_UX")
    overall = round((tech * 0.35) + (on_page * 0.35) + (sdata * 0.15) + (a11y * 0.15))

    return SiteAuditAnalysis(
        overall_score=overall,
        technical_score=tech,
        on_page_score=on_page,
        structured_data_score=sdata,
        accessibility_ux_score=a11y,
        pages=analyzed_pages,
        issues=issues,
        summary={
            "pages_crawled": len(analyzed_pages),
            "pages_skipped": crawl.pages_skipped,
            "issues_total": len(issues),
            "critical_count": sum(1 for i in issues if i.severity == "CRITICAL"),
            "high_count": sum(1 for i in issues if i.severity == "HIGH"),
            "medium_count": sum(1 for i in issues if i.severity == "MEDIUM"),
            "low_count": sum(1 for i in issues if i.severity == "LOW"),
            "sitemap_urls": crawl.sitemap_urls,
        },
    )


def _check_url_readability(url: str) -> dict[str, Any]:
    parsed = urlparse(url)
    path = parsed.path or "/"
    has_query = bool(parsed.query)
    has_uppercase = any(c.isupper() for c in path)
    has_underscores = "_" in path
    return {
        "path": path,
        "is_clean": not (has_query or has_uppercase or has_underscores),
        "has_query_params": has_query,
        "has_uppercase": has_uppercase,
        "has_underscores": has_underscores,
    }


def analyze_readability(text: str) -> dict[str, Any]:
    """Computes basic deterministic readability indicators (sentence & word metrics)."""
    sentences = [s.strip() for s in re.split(r"[.!?]+", text or "") if s.strip()]
    words = re.findall(r"\b\w+\b", text or "")
    s_count = max(len(sentences), 1)
    w_count = len(words)
    avg_sentence_len = round(w_count / s_count, 2) if w_count else 0.0
    grade = (
        "Concise / Easy"
        if avg_sentence_len <= 14
        else "Standard"
        if avg_sentence_len <= 22
        else "Dense / Consider Splitting"
    )
    return {
        "word_count": w_count,
        "sentence_count": len(sentences),
        "avg_words_per_sentence": avg_sentence_len,
        "assessment": grade,
    }


class _CroElementParser(HTMLParser):
    """Lightweight HTML parser extracting CRO-specific elements (CTAs, buttons, forms)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cta_texts: list[str] = []
        self.form_count: int = 0
        self.form_field_count: int = 0
        self._in_button = False
        self._button_buf: list[str] = []
        self._in_cta_link = False
        self._cta_link_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "form":
            self.form_count += 1
        elif t in ("input", "select", "textarea"):
            itype = attr_map.get("type", "text").strip().lower()
            if itype in ("submit", "button"):
                val = attr_map.get("value", "").strip()
                if val:
                    self.cta_texts.append(val)
            elif itype != "hidden":
                self.form_field_count += 1
        elif t == "button":
            self._in_button = True
            self._button_buf = []
        elif t == "a":
            cls = attr_map.get("class", "").lower()
            role = attr_map.get("role", "").lower()
            if "btn" in cls or "button" in cls or "cta" in cls or role == "button":
                self._in_cta_link = True
                self._cta_link_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "button" and self._in_button:
            self._in_button = False
            txt = " ".join("".join(self._button_buf).split())
            if txt:
                self.cta_texts.append(txt)
        elif t == "a" and self._in_cta_link:
            self._in_cta_link = False
            txt = " ".join("".join(self._cta_link_buf).split())
            if txt:
                self.cta_texts.append(txt)

    def handle_data(self, data: str) -> None:
        if self._in_button:
            self._button_buf.append(data)
        elif self._in_cta_link:
            self._cta_link_buf.append(data)


def extract_landing_page_cro_signals(html: str, url: str) -> dict[str, Any]:
    """Extracts structured CRO & on-page conversion signals from a landing page's HTML."""
    signals = parse_html_signals(html)
    cro_parser = _CroElementParser()
    cro_parser.feed(html or "")
    cro_parser.close()

    deduped_ctas = list(dict.fromkeys(c[:80] for c in cro_parser.cta_texts if c.strip()))[:15]
    readability = analyze_readability(signals.body_text)
    return {
        "url": url,
        "title": signals.title,
        "meta_description": signals.meta_description,
        "has_viewport_meta": signals.has_viewport_meta,
        "h1": signals.headings.get("h1", [])[:5],
        "h2": signals.headings.get("h2", [])[:12],
        "h3": signals.headings.get("h3", [])[:12],
        "cta_texts": deduped_ctas,
        "form_count": cro_parser.form_count,
        "form_field_count": cro_parser.form_field_count,
        "images_total": signals.images_total,
        "images_missing_alt": signals.images_missing_alt,
        "links_count": len(signals.links),
        "schema_types": _extract_schema_types(signals.json_ld_blocks),
        "word_count": signals.word_count,
        "readability": readability,
        "body_text_excerpt": signals.body_text[:6000],
    }
