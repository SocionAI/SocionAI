"""Helpers for WhatsApp Phase 1 bulk campaign recipient parsing, CSV export, pacing, and Official Groups API gating."""

from __future__ import annotations

import base64
import csv
import io
import re
from typing import Any

from app.core.exceptions import ValidationException
from app.modules.crm.import_export import parse_tabular_bytes as _parse_crm_rows
from app.modules.integrations.whatsapp.schemas import (
    WhatsAppCampaignParseRecipientsRequestDTO,
    WhatsAppCampaignParseRecipientsResponseDTO,
    WhatsAppCampaignRecipientInputDTO,
    WhatsAppGroupsEligibilityDTO,
)
from app.modules.integrations.whatsapp.validators import normalize_e164_phone

_PHONE_CANDIDATES = (
    "phone",
    "phone_e164",
    "mobile",
    "number",
    "whatsapp",
    "whatsapp_number",
    "tel",
    "contact",
)
_NAME_CANDIDATES = ("name", "full_name", "profile_name", "customer_name", "first_name")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    """Prevents spreadsheet formula injection (CWE-1236) on exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return f"'{text}"
    return text


def _pick_column(
    headers: list[str], preferred: str | None, candidates: tuple[str, ...]
) -> str | None:
    if preferred and preferred in headers:
        return preferred
    lower_map = {h.strip().lower(): h for h in headers}
    if preferred and preferred.strip().lower() in lower_map:
        return lower_map[preferred.strip().lower()]
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    for h in headers:
        hl = h.strip().lower()
        if any(cand in hl for cand in candidates):
            return h
    return None


def parse_campaign_recipients(
    dto: WhatsAppCampaignParseRecipientsRequestDTO,
) -> WhatsAppCampaignParseRecipientsResponseDTO:
    """Parses CSV, minimal OOXML XLSX (base64), or pasted lines into normalized recipient rows with variables."""
    fmt = dto.source_format.upper().strip()
    raw_rows: list[dict[str, str]] = []
    headers: list[str] = []

    if fmt == "XLSX":
        if not dto.content_base64:
            raise ValidationException("Provide content_base64 for XLSX recipient imports.")
        try:
            payload = base64.b64decode(dto.content_base64)
        except Exception as exc:
            raise ValidationException("Invalid base64 payload for XLSX file.") from exc
        if len(payload) > 5 * 1024 * 1024:
            raise ValidationException("XLSX file exceeds the 5 MB limit.")
        raw_rows = _parse_crm_rows(payload, "XLSX")
        if raw_rows:
            headers = [str(k) for k in raw_rows[0]]
    elif fmt == "CSV":
        text = (dto.content_text or "").strip()
        if not text and dto.content_base64:
            try:
                text = base64.b64decode(dto.content_base64).decode("utf-8-sig")
            except Exception as exc:
                raise ValidationException("Invalid UTF-8/base64 CSV payload.") from exc
        if not text:
            raise ValidationException("CSV content is empty.")
        raw_rows = _parse_crm_rows(text.encode("utf-8"), "CSV")
        if raw_rows:
            headers = [str(k) for k in raw_rows[0]]
    else:
        text = (dto.content_text or "").strip()
        if not text:
            raise ValidationException("Paste at least one phone number or comma-separated row.")
        lines = [ln.strip() for ln in re.split(r"[\r\n]+", text) if ln.strip()]
        if not lines:
            raise ValidationException("No recipient lines found.")
        first_parts = [p.strip() for p in lines[0].split(",")]
        looks_like_header = any(
            p.lower() in _PHONE_CANDIDATES or p.lower() in _NAME_CANDIDATES for p in first_parts
        )
        if looks_like_header:
            raw_rows = _parse_crm_rows("\n".join(lines).encode("utf-8"), "CSV")
            if raw_rows:
                headers = [str(k) for k in raw_rows[0]]
        else:
            max_cols = max(len(ln.split(",")) for ln in lines)
            headers = ["phone"]
            if max_cols >= 2:
                headers.append("name")
            for idx in range(2, max_cols):
                headers.append(f"var_{idx - 1}")
            for ln in lines:
                parts = [p.strip() for p in ln.split(",")]
                row_map = {
                    headers[i]: (parts[i] if i < len(parts) else "") for i in range(len(headers))
                }
                raw_rows.append(row_map)

    if len(raw_rows) > 5000:
        raise ValidationException("Bulk campaign import is capped at 5,000 rows per upload.")

    phone_col = _pick_column(headers, dto.phone_column, _PHONE_CANDIDATES) or (
        headers[0] if headers else None
    )
    name_col = _pick_column(headers, dto.name_column, _NAME_CANDIDATES)
    if not phone_col:
        raise ValidationException("Could not detect a phone number column in the uploaded data.")

    seen_phones: set[str] = set()
    parsed: list[WhatsAppCampaignRecipientInputDTO] = []
    invalid_count = 0
    duplicate_count = 0
    sample_errors: list[str] = []

    for row_idx, row in enumerate(raw_rows, start=1):
        raw_phone = str(row.get(phone_col, "") or "").strip()
        if not raw_phone:
            invalid_count += 1
            if len(sample_errors) < 10:
                sample_errors.append(f"Row {row_idx}: missing phone number.")
            continue
        try:
            normalized = normalize_e164_phone(raw_phone)
        except ValidationException:
            invalid_count += 1
            if len(sample_errors) < 10:
                sample_errors.append(f"Row {row_idx}: invalid E.164 phone '{raw_phone}'.")
            continue
        if normalized in seen_phones:
            duplicate_count += 1
            continue
        seen_phones.add(normalized)
        profile_name = str(row.get(name_col, "") or "").strip() or None if name_col else None
        variables: dict[str, Any] = {}
        var_pos = 1
        for h in headers:
            if h == phone_col:
                continue
            val = str(row.get(h, "") or "").strip()
            if val:
                variables[h] = val
                variables[str(var_pos)] = val
            var_pos += 1
        if profile_name and "name" not in variables:
            variables["name"] = profile_name
        parsed.append(
            WhatsAppCampaignRecipientInputDTO(
                phone_e164=normalized,
                profile_name=profile_name,
                variables=variables,
            )
        )

    return WhatsAppCampaignParseRecipientsResponseDTO(
        headers=headers,
        total_rows=len(raw_rows),
        valid_count=len(parsed),
        invalid_count=invalid_count,
        duplicate_count=duplicate_count,
        rows=parsed,
        sample_errors=sample_errors,
    )


def build_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    """Renders formula-injection-safe UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([sanitize_csv_cell(h) for h in headers])
    for r in rows:
        writer.writerow([sanitize_csv_cell(cell) for cell in r])
    return buf.getvalue().encode("utf-8")


def build_official_groups_eligibility(*, enabled: bool) -> WhatsAppGroupsEligibilityDTO:
    """Returns verified Meta Official WhatsApp Groups API eligibility & feature-flag state."""
    return WhatsAppGroupsEligibilityDTO(
        feature_flag="WHATSAPP_OFFICIAL_GROUPS_API_ENABLED",
        enabled=enabled,
        eligible_account_type="Official Business Account (OBA) on Cloud API",
        join_model="INVITE_ONLY_LINK",
        max_participants_per_group=8,
        max_groups_per_phone=10000,
        required_webhook_fields=[
            "group_lifecycle_update",
            "group_participants_update",
            "group_settings_update",
            "group_status_update",
        ],
        required_permissions=["whatsapp_business_messaging"],
        unsupported_features=[
            "calling_api",
            "disappearing_messages",
            "view_once_media",
            "authentication_templates",
            "commerce_messages",
            "interactive_messages",
        ],
        consumer_group_scraping_allowed=False,
        policy_note=(
            "Official Meta Groups API is feature-flagged OFF by default pending OBA verification "
            "and required webhook subscriptions. Unofficial consumer group scraping and broadcasts "
            "remain prohibited (HTTP 422)."
            if not enabled
            else "Official Meta Groups API flag is enabled. Invite-only links apply (max 8 participants/group)."
        ),
    )


def validate_campaign_pacing(min_delay_seconds: int, max_delay_seconds: int) -> None:
    """Validates compliant Cloud API pacing bounds."""
    if max_delay_seconds and max_delay_seconds < min_delay_seconds:
        raise ValidationException(
            "max_delay_seconds must be greater than or equal to min_delay_seconds."
        )
