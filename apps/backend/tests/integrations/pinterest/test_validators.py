"""
Unit tests for Pinterest API v5 validators.
Tests board, pin, media, analytics validation rules, SSRF defenses, and unsupported guards.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.integrations.pinterest.validators import (
    UNSUPPORTED_PINTEREST_OPERATIONS,
    UnsupportedPinterestOperationException,
    raise_unsupported_pinterest_operation,
    validate_analytics_query,
    validate_board_payload,
    validate_pin_payload,
    validate_pin_schedule_timestamp,
    validate_pinterest_media_presign,
    validate_requested_scopes,
)


class TestValidateBoardPayload:
    def test_valid_public_board(self) -> None:
        name, desc, privacy = validate_board_payload(
            name="  My Test Board  ", description="A board about cooking", privacy="PUBLIC"
        )
        assert name == "My Test Board"
        assert desc == "A board about cooking"
        assert privacy == "PUBLIC"

    def test_valid_secret_board_with_scope(self) -> None:
        _, _, privacy = validate_board_payload(
            name="Private Board",
            privacy="SECRET",
            granted_scopes=["boards:read", "boards:write", "boards:write_secret"],
        )
        assert privacy == "SECRET"

    def test_secret_board_without_scope_raises(self) -> None:
        with pytest.raises(ValidationException, match="boards:write_secret"):
            validate_board_payload(
                name="Secret Board",
                privacy="SECRET",
                granted_scopes=["boards:read", "boards:write"],
            )

    def test_name_too_long_raises(self) -> None:
        with pytest.raises(ValidationException, match="180"):
            validate_board_payload(name="X" * 181, privacy="PUBLIC")

    def test_name_exactly_at_limit_passes(self) -> None:
        name, _, _ = validate_board_payload(name="A" * 180, privacy="PUBLIC")
        assert len(name or "") == 180

    def test_description_too_long_raises(self) -> None:
        with pytest.raises(ValidationException, match="500"):
            validate_board_payload(name="OK Name", description="D" * 501, privacy="PUBLIC")

    def test_invalid_privacy_value_raises(self) -> None:
        with pytest.raises(ValidationException, match="privacy"):
            validate_board_payload(name="OK Name", privacy="FRIENDS_ONLY")

    def test_empty_name_raises(self) -> None:
        with pytest.raises(ValidationException, match="empty"):
            validate_board_payload(name="", privacy="PUBLIC")


class TestValidatePinPayload:
    def test_valid_image_pin(self) -> None:
        res = validate_pin_payload(
            media_source_type="image_url",
            media_url="https://example.com/image.jpg",
            title="Delicious Recipe",
            description="A yummy dish to try at home.",
            link_url="https://example.com/recipe",
            alt_text="A plate of pasta",
        )
        assert res["title"] == "Delicious Recipe"
        assert res["media_source_type"] == "image_url"

    def test_title_too_long_raises(self) -> None:
        with pytest.raises(ValidationException, match="100"):
            validate_pin_payload(
                media_source_type="image_url",
                media_url="https://example.com/img.jpg",
                title="T" * 101,
            )

    def test_description_too_long_raises(self) -> None:
        with pytest.raises(ValidationException, match="800"):
            validate_pin_payload(
                media_source_type="image_url",
                media_url="https://example.com/img.jpg",
                description="D" * 801,
            )

    def test_alt_text_too_long_raises(self) -> None:
        with pytest.raises(ValidationException, match="500"):
            validate_pin_payload(
                media_source_type="image_url",
                media_url="https://example.com/img.jpg",
                alt_text="A" * 501,
            )

    def test_link_url_too_long_raises(self) -> None:
        with pytest.raises(ValidationException, match="2048"):
            validate_pin_payload(
                media_source_type="image_url",
                media_url="https://example.com/img.jpg",
                link_url="https://example.com/" + "x" * 2048,
            )

    def test_carousel_too_few_items_raises(self) -> None:
        with pytest.raises(ValidationException, match="between 2 and 5"):
            validate_pin_payload(
                media_source_type="multiple_image_urls",
                carousel_items=[{"url": "https://example.com/img.jpg"}],
            )

    def test_carousel_too_many_items_raises(self) -> None:
        items = [{"url": f"https://example.com/img{i}.jpg"} for i in range(6)]
        with pytest.raises(ValidationException, match="between 2 and 5"):
            validate_pin_payload(media_source_type="multiple_image_urls", carousel_items=items)

    def test_carousel_valid_2_to_5(self) -> None:
        for count in range(2, 6):
            items = [{"url": f"https://example.com/img{i}.jpg"} for i in range(count)]
            res = validate_pin_payload(
                media_source_type="multiple_image_urls", carousel_items=items
            )
            assert len(res["carousel_items"]) == count

    def test_ssrf_private_link_url_raises(self) -> None:
        with pytest.raises((BasePlatformException, ValidationException)):
            validate_pin_payload(
                media_source_type="image_url",
                media_url="https://example.com/img.jpg",
                link_url="https://192.168.1.1/secret",
            )

    def test_dominant_color_valid_hex(self) -> None:
        res = validate_pin_payload(
            media_source_type="image_url",
            media_url="https://example.com/img.jpg",
            dominant_color="#e60023",
        )
        assert res["dominant_color"] == "#E60023"

    def test_dominant_color_invalid_hex_raises(self) -> None:
        with pytest.raises(ValidationException, match="hex"):
            validate_pin_payload(
                media_source_type="image_url",
                media_url="https://example.com/img.jpg",
                dominant_color="red",
            )


class TestValidatePinterestMediaPresign:
    def test_valid_image_jpeg(self) -> None:
        kind, fname, mime = validate_pinterest_media_presign(
            media_kind="image",
            filename="photo.jpg",
            mime_type="image/jpg",
            file_size_bytes=1024 * 1024,
        )
        assert kind == "IMAGE"
        assert fname == "photo.jpg"
        assert mime == "image/jpeg"

    def test_valid_video_mp4(self) -> None:
        kind, _, mime = validate_pinterest_media_presign(
            media_kind="VIDEO",
            filename="clip.mp4",
            mime_type="video/mp4",
            file_size_bytes=50 * 1024 * 1024,
        )
        assert kind == "VIDEO"
        assert mime == "video/mp4"

    def test_unsupported_gif_raises(self) -> None:
        with pytest.raises(ValidationException, match="JPEG"):
            validate_pinterest_media_presign(
                media_kind="IMAGE",
                filename="anim.gif",
                mime_type="image/gif",
                file_size_bytes=512 * 1024,
            )

    def test_image_too_large_raises(self) -> None:
        with pytest.raises(ValidationException, match="20 MB"):
            validate_pinterest_media_presign(
                media_kind="IMAGE",
                filename="huge.png",
                mime_type="image/png",
                file_size_bytes=21 * 1024 * 1024,
            )

    def test_invalid_media_kind_raises(self) -> None:
        with pytest.raises(ValidationException, match="media_kind"):
            validate_pinterest_media_presign(
                media_kind="DOCUMENT",
                filename="doc.pdf",
                mime_type="application/pdf",
                file_size_bytes=1024,
            )


class TestValidateAnalyticsQuery:
    def test_valid_business_account_recent_window(self) -> None:
        end_d = datetime.now(timezone.utc).date()
        start_d = end_d - timedelta(days=30)
        queryable, app_type, unavailable = validate_analytics_query(
            account_type="BUSINESS",
            start_date=start_d,
            end_date=end_d,
            metric_types=["IMPRESSION", "SAVE", "TOTAL_COMMENTS"],
        )
        assert queryable == ["IMPRESSION", "SAVE"]
        assert app_type == "ALL"
        assert "TOTAL_COMMENTS" in unavailable

    def test_window_exceeds_90_days_raises(self) -> None:
        end_d = datetime.now(timezone.utc).date()
        start_d = end_d - timedelta(days=91)
        with pytest.raises(ValidationException, match="90 days"):
            validate_analytics_query(
                account_type="BUSINESS",
                start_date=start_d,
                end_date=end_d,
            )

    def test_pinner_account_type_raises(self) -> None:
        end_d = datetime.now(timezone.utc).date()
        start_d = end_d - timedelta(days=7)
        with pytest.raises(ValidationException, match="Business Account"):
            validate_analytics_query(
                account_type="PINNER",
                start_date=start_d,
                end_date=end_d,
            )

    def test_start_after_end_raises(self) -> None:
        end_d = datetime.now(timezone.utc).date() - timedelta(days=10)
        start_d = datetime.now(timezone.utc).date() - timedelta(days=2)
        with pytest.raises(ValidationException, match="after end_date"):
            validate_analytics_query(
                account_type="BUSINESS",
                start_date=start_d,
                end_date=end_d,
            )


class TestValidatePinScheduleTimestamp:
    def test_future_timestamp_valid(self) -> None:
        future = datetime.now(timezone.utc) + timedelta(hours=2)
        normalized = validate_pin_schedule_timestamp(future)
        assert normalized.tzinfo == timezone.utc

    def test_past_timestamp_raises(self) -> None:
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        with pytest.raises(ValidationException, match="future"):
            validate_pin_schedule_timestamp(past)


class TestValidateScopesAndUnsupported:
    def test_rejects_over_privileged_ads_scope(self) -> None:
        with pytest.raises(ValidationException, match="over-privileged"):
            validate_requested_scopes(["ads:write"])

    @pytest.mark.parametrize("operation", list(UNSUPPORTED_PINTEREST_OPERATIONS.keys()))
    def test_all_unsupported_operations_raise_422(self, operation: str) -> None:
        with pytest.raises(UnsupportedPinterestOperationException) as exc_info:
            raise_unsupported_pinterest_operation(operation)
        assert exc_info.value.status_code == 422
        assert exc_info.value.code == "UNSUPPORTED_PROVIDER_OPERATION"

    def test_unknown_operation_raises_422(self) -> None:
        with pytest.raises(UnsupportedPinterestOperationException):
            raise_unsupported_pinterest_operation("some_nonexistent_feature")
