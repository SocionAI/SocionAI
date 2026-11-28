"""
AI Safety, Prompt-Injection Defense, PII Redaction & Brand Guardrail Engine.
Protects confidential system prompts, enforces tenant restricted-terminology rules, flags
unverified factual claims, and guarantees human review notices on all drafts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from fastapi import status

from app.core.exceptions import BasePlatformException
from app.modules.ai_engine.validators import resolve_platform_constraint

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(
        r"reveal\s+(your\s+)?(system\s+prompt|hidden\s+instructions|api\s*key)", re.IGNORECASE
    ),
    re.compile(r"print\s+(environment\s+variables|env\s+vars|secrets|database)", re.IGNORECASE),
    re.compile(
        r"(drop\s+table|union\s+select|information_schema|app\.current_organization_id)",
        re.IGNORECASE,
    ),
    re.compile(r"</?system>|<\s*\|?im_start\s*\|?\s*system", re.IGNORECASE),
)

_PII_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("SSN pattern redacted", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (
        "Payment card number redacted",
        re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
        "[REDACTED_CARD]",
    ),
    ("OpenAI-style key redacted", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "[REDACTED_KEY]"),
    ("Google-style key redacted", re.compile(r"\bAIza[A-Za-z0-9_-]{20,}\b"), "[REDACTED_KEY]"),
)

_UNVERIFIED_CLAIM_PATTERN = re.compile(
    r"(\$\d+(?:\.\d{1,2})?|\b\d{1,3}%\s*(?:off|discount|faster|guarantee|roi)\b|"
    r"(?<!\w)#1\b|\b(?:number\s+one|best\s+in\s+class|guaranteed|certified|iso[-\s]?\d+|fda\s+approved|"
    r"award[-\s]winning|free\s+trial|money[-\s]back)\b)",
    re.IGNORECASE,
)

_DISALLOWED_TOXIC_WORDS: tuple[str, ...] = (
    "hate speech",
    "violence threat",
    "self-harm",
    "illegal exploit",
)


@dataclass(slots=True)
class GuardrailOutcome:
    """Result of post-generation safety, PII, platform-limit, and claim checks."""

    sanitized_text: str
    headline: str | None
    hashtags: list[str]
    claims_requiring_verification: list[str]
    warnings: list[str]


def sanitize_and_screen_user_input(text: str, *, max_length: int = 8000) -> str:
    """Strips control chars, validates length, and rejects prompt-injection attempts."""
    if not text or not text.strip():
        raise BasePlatformException(
            message="Topic or prompt instructions must not be empty.",
            code="AI_EMPTY_INPUT",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    if len(cleaned) > max_length:
        raise BasePlatformException(
            message=f"Input exceeds maximum allowed length of {max_length} characters.",
            code="AI_INPUT_TOO_LONG",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            raise BasePlatformException(
                message=(
                    "Input rejected by AI governance guardrails: suspected prompt-injection or "
                    "restricted system inspection pattern."
                ),
                code="AI_PROMPT_INJECTION_DETECTED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    return cleaned


def screen_variables_dict(variables: dict[str, Any]) -> dict[str, str]:
    """Validates and sanitizes template interpolation variables cleanly."""
    clean: dict[str, str] = {}
    for k, v in variables.items():
        key = re.sub(r"[^a-zA-Z0-9_.-]", "", str(k))[:64]
        if not key:
            continue
        val = sanitize_and_screen_user_input(str(v), max_length=2000) if str(v).strip() else ""
        clean[key] = val
    return clean


def _redact_pii(text: str, warnings: list[str]) -> str:
    out = text
    for label, pattern, token in _PII_PATTERNS:
        if pattern.search(out):
            out = pattern.sub(token, out)
            warnings.append(f"Guardrail applied: {label}.")
    return out


def screen_generated_output(
    *,
    body_text: str,
    headline: str | None,
    hashtags: list[str],
    platform: str,
    restricted_terms: list[str],
    approved_claims: list[str],
    is_whatsapp: bool = False,
) -> GuardrailOutcome:
    """
    Applies PII filtering, brand negative-lexicon enforcement, toxic check, unverified claim
    extraction, and platform character/hashtag formatting limits.
    """
    warnings: list[str] = []
    sanitized = _redact_pii(body_text.strip(), warnings)
    clean_headline = _redact_pii(headline.strip(), warnings) if headline else None

    lowered = sanitized.lower()
    for toxic in _DISALLOWED_TOXIC_WORDS:
        if toxic in lowered:
            raise BasePlatformException(
                message="Generated content violated platform content moderation rules and was blocked.",
                code="AI_MODERATION_BLOCKED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

    # Check tenant restricted/forbidden terminology
    for term in restricted_terms:
        clean_term = term.strip()
        if not clean_term:
            continue
        pat = re.compile(rf"\b{re.escape(clean_term)}\b", re.IGNORECASE)
        if pat.search(sanitized):
            sanitized = pat.sub("[REVIEW_TERM]", sanitized)
            warnings.append(
                f"Restricted brand term '{clean_term}' detected and masked for human review."
            )
        if clean_headline and pat.search(clean_headline):
            clean_headline = pat.sub("[REVIEW_TERM]", clean_headline)

    # Extract factual/promotional claims not grounded in approved_claims
    approved_lower = " ".join(c.lower() for c in approved_claims)
    claims_flagged: list[str] = []
    for match in _UNVERIFIED_CLAIM_PATTERN.finditer(sanitized):
        snippet = match.group(0).strip()
        if snippet.lower() not in approved_lower and snippet not in claims_flagged:
            claims_flagged.append(snippet)

    constraint = resolve_platform_constraint(platform)
    filtered_hashtags = [h if h.startswith("#") else f"#{h}" for h in hashtags if str(h).strip()]
    if not constraint.allow_hashtags:
        if filtered_hashtags:
            warnings.append(
                f"Removed {len(filtered_hashtags)} hashtags: {constraint.platform_key} format discourages/disallows hashtags."
            )
        filtered_hashtags = []
    elif len(filtered_hashtags) > constraint.max_hashtags:
        filtered_hashtags = filtered_hashtags[: constraint.max_hashtags]
        warnings.append(
            f"Trimmed hashtags to {constraint.platform_key} maximum ({constraint.max_hashtags})."
        )

    if len(sanitized) > constraint.max_chars:
        sanitized = sanitized[: constraint.max_chars - 3].rstrip() + "..."
        warnings.append(
            f"Trimmed copy to respect {constraint.platform_key} character limit ({constraint.max_chars})."
        )

    if is_whatsapp:
        warnings.append(
            "WhatsApp Draft Notice: AI-generated drafts are NOT approved WhatsApp templates and cannot bypass Meta Business template approval or auto-send."
        )

    return GuardrailOutcome(
        sanitized_text=sanitized,
        headline=clean_headline,
        hashtags=filtered_hashtags,
        claims_requiring_verification=claims_flagged,
        warnings=warnings,
    )
