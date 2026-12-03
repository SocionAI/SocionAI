"""
Comprehensive Tests for Prompt 37:
- Capability-Gated AI Image Operations & Provider Failover (`ai_engine`)
- Pure-Python Media Upload Security Screening, Magic-Byte Validation, SVG XSS Sanitization & PNG Resizing
- Creative Export Validation / Rendering (SVG, PDF, PNG, Client-Canvas JPEG/WebP, Honest 422 Fallback)
- Multi-Platform Canvas Adaptation & Distortion Review Warnings
"""

from __future__ import annotations

import uuid
import zlib
from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.exceptions import ValidationException
from app.modules.ai_engine import gateway as ai_gateway
from app.modules.ai_engine.adapters import (
    GeminiAiAdapter,
    OpenAiAdapter,
    SandboxDeterministicAiAdapter,
    StabilityAiAdapter,
    _generate_valid_png_bytes,
)
from app.modules.ai_engine.ports import (
    AiGenerationRequest,
    AiImageEditOperation,
    AiImageOperationRequest,
    AiProviderError,
)
from app.modules.creative_studio.exporters import (
    ExportRendererRequiredException,
    render_creative_export,
)
from app.modules.creative_studio.media_processor import (
    EICAR_SIGNATURE,
    compute_aspect_ratio_label,
    detect_magic_mime_and_dimensions,
    inspect_and_validate_upload,
    resize_png_bytes,
    sanitize_svg_bytes,
)
from app.modules.creative_studio.presets import (
    DEFAULT_SYSTEM_TEMPLATES,
    PLATFORM_FORMAT_CATALOG,
    adapt_canvas_to_format,
)
from tests.tenancy_helpers import create_mock_db_session


def _make_minimal_jpeg_bytes(width: int = 320, height: int = 180) -> bytes:
    # Minimal valid SOI + SOF0 frame + EOI for magic-byte & dimension tests
    sof0 = (
        b"\xff\xc0\x00\x11\x08"
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
        + b"\x03\x01\x11\x00\x02\x11\x00\x03\x11\x00"
    )
    return b"\xff\xd8" + sof0 + b"\xff\xd9"


def _make_minimal_webp_vp8x(width: int = 400, height: int = 300) -> bytes:
    w_m1 = (width - 1).to_bytes(3, "little")
    h_m1 = (height - 1).to_bytes(3, "little")
    vp8x = b"VP8X" + (10).to_bytes(4, "little") + b"\x00\x00\x00\x00" + w_m1 + h_m1
    riff_size = (4 + len(vp8x)).to_bytes(4, "little")
    return b"RIFF" + riff_size + b"WEBP" + vp8x


def _make_minimal_woff2() -> bytes:
    return b"wOF2" + b"\x00" * 32


@pytest.mark.asyncio
async def test_ai_adapters_capability_gating_and_image_operations() -> None:
    png_src = _generate_valid_png_bytes(width=64, height=64)

    # 1. Gemini adapter intentionally does not support image editing -> raises 422 AI_CAPABILITY_UNSUPPORTED
    gemini = GeminiAiAdapter()
    with pytest.raises(AiProviderError) as exc_gem:
        await gemini.operate_image(
            AiImageOperationRequest(
                operation=AiImageEditOperation.REMOVE_BACKGROUND,
                model_key="gemini-2.5-pro",
                source_image_bytes=png_src,
            ),
            api_key="test-key",
        )
    assert exc_gem.value.code == "AI_CAPABILITY_UNSUPPORTED"
    assert exc_gem.value.status_code == 422

    # 2. OpenAI adapter supports VARIATION & EDIT, denies REMOVE_BACKGROUND
    def openai_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Bearer sk-test"
        import base64

        return httpx.Response(
            200,
            json={"data": [{"b64_json": base64.b64encode(png_src).decode("ascii")}]},
        )

    openai = OpenAiAdapter(transport=httpx.MockTransport(openai_handler))
    res_var = await openai.operate_image(
        AiImageOperationRequest(
            operation=AiImageEditOperation.VARIATION,
            model_key="gpt-image-1",
            source_image_bytes=png_src,
            prompt="Modern minimalist aesthetic",
        ),
        api_key="sk-test",
    )
    assert len(res_var.images) == 1
    assert res_var.provider_key == "openai"

    with pytest.raises(AiProviderError) as exc_oai:
        await openai.operate_image(
            AiImageOperationRequest(
                operation=AiImageEditOperation.REMOVE_BACKGROUND,
                model_key="gpt-image-1",
                source_image_bytes=png_src,
            ),
            api_key="sk-test",
        )
    assert exc_oai.value.code == "AI_CAPABILITY_UNSUPPORTED"

    # 3. Stability adapter supports REMOVE_BACKGROUND, ENHANCE_UPSCALE, EXPAND_OUTPAINT
    def stability_handler(request: httpx.Request) -> httpx.Response:
        assert "/v2beta/stable-image/" in str(request.url)
        return httpx.Response(200, content=png_src, headers={"content-type": "image/png"})

    stability = StabilityAiAdapter(transport=httpx.MockTransport(stability_handler))
    for op in (
        AiImageEditOperation.REMOVE_BACKGROUND,
        AiImageEditOperation.ENHANCE_UPSCALE,
        AiImageEditOperation.EXPAND_OUTPAINT,
    ):
        res_st = await stability.operate_image(
            AiImageOperationRequest(
                operation=op,
                model_key="stable-image-core",
                source_image_bytes=png_src,
                expand_left=64,
                expand_right=64,
            ),
            api_key="st-test",
        )
        assert res_st.provider_key == "stability"
        assert res_st.images[0].image_bytes.startswith(b"\x89PNG")

    # 4. Sandbox adapter strictly enforces capability matrix for routed provider
    sandbox = SandboxDeterministicAiAdapter()
    with pytest.raises(AiProviderError) as exc_sbx:
        await sandbox.operate_image(
            AiImageOperationRequest(
                operation=AiImageEditOperation.REMOVE_BACKGROUND,
                model_key="gpt-image-1",
                source_image_bytes=png_src,
                metadata={"routed_provider_key": "openai"},
            ),
            api_key=None,
        )
    assert exc_sbx.value.code == "AI_CAPABILITY_UNSUPPORTED"

    sbx_ok = await sandbox.operate_image(
        AiImageOperationRequest(
            operation=AiImageEditOperation.REMOVE_BACKGROUND,
            model_key="stable-image-core",
            source_image_bytes=png_src,
            metadata={"routed_provider_key": "stability"},
        ),
        api_key=None,
    )
    assert sbx_ok.is_sandbox is True
    assert sbx_ok.images[0].image_bytes.startswith(b"\x89PNG")

    # 5. Sandbox structured text outputs for Design Generation & Recommendations
    rec_res = await sandbox.generate_text(
        AiGenerationRequest(
            model_key="gemini-2.5-pro",
            system_instructions="Use customer brand voice.",
            user_prompt="Create creative recommendations for launch.",
            response_format="JSON",
            metadata={"brand_name": "Harbor Coffee", "operation_type": "CREATIVE_RECOMMENDATIONS"},
        ),
        api_key=None,
    )
    assert rec_res.is_sandbox is True
    assert "headlines" in rec_res.text or "improved_brief" in rec_res.text


@pytest.mark.asyncio
async def test_gateway_image_operation_routing_and_capability_failover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    png_src = _generate_valid_png_bytes(width=32, height=32)

    monkeypatch.setattr(ai_gateway, "seed_ai_catalog", AsyncMock())
    monkeypatch.setattr(ai_gateway, "_load_provider_configs_by_key", AsyncMock(return_value={}))
    monkeypatch.setattr(ai_gateway, "resolve_platform_api_key", AsyncMock(return_value=None))

    async def fake_supports(
        _db: object, *, provider_key: str, model_key: str, capability_key: str
    ) -> bool:
        # Only stability supports background_removal
        return provider_key == "stability" and capability_key == "background_removal"

    monkeypatch.setattr(ai_gateway, "model_supports_capability", fake_supports)

    # Requesting openai directly for background_removal must fail transparently (422)
    with pytest.raises(AiProviderError) as denied:
        await ai_gateway.execute_image_operation_with_failover(
            db,
            organization_id=org_id,
            preferred_provider_key="openai",
            request=AiImageOperationRequest(
                operation=AiImageEditOperation.REMOVE_BACKGROUND,
                model_key="gpt-image-1",
                source_image_bytes=png_src,
            ),
        )
    assert denied.value.code == "AI_CAPABILITY_UNSUPPORTED"

    # Without preferred provider, gateway automatically skips incapable providers & selects stability
    res, trail = await ai_gateway.execute_image_operation_with_failover(
        db,
        organization_id=org_id,
        request=AiImageOperationRequest(
            operation=AiImageEditOperation.REMOVE_BACKGROUND,
            model_key="",
            source_image_bytes=png_src,
        ),
    )
    assert res.provider_key == "stability"
    assert any(item["status"] == "SUCCEEDED" for item in trail)


def test_media_processor_security_magic_bytes_svg_and_png_resize() -> None:
    png_bytes = _generate_valid_png_bytes(width=128, height=64)
    mime, ftype, w, h = detect_magic_mime_and_dimensions(png_bytes)
    assert mime == "image/png"
    assert ftype == "png"
    assert (w, h) == (128, 64)

    # JPEG, WebP & WOFF2 magic-byte detection
    assert detect_magic_mime_and_dimensions(_make_minimal_jpeg_bytes(640, 480)) == (
        "image/jpeg",
        "jpeg",
        640,
        480,
    )
    assert detect_magic_mime_and_dimensions(_make_minimal_webp_vp8x(800, 600)) == (
        "image/webp",
        "webp",
        800,
        600,
    )
    assert detect_magic_mime_and_dimensions(_make_minimal_woff2()) == (
        "font/woff2",
        "woff2",
        None,
        None,
    )

    # Rejects EICAR malware test signature & dangerous extensions
    with pytest.raises(ValidationException, match="malware"):
        inspect_and_validate_upload(EICAR_SIGNATURE, filename="logo.png")
    with pytest.raises(ValidationException, match="prohibited file extension"):
        inspect_and_validate_upload(png_bytes, filename="payload.exe")

    # Rejects SVG XSS vectors (script, DOCTYPE, javascript:) and strips onload/external href
    with pytest.raises(ValidationException, match="script"):
        sanitize_svg_bytes(
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
        )
    with pytest.raises(ValidationException, match="DOCTYPE"):
        sanitize_svg_bytes(b'<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg/>')

    dirty_svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40" onload="alert(1)">'
        b'<rect width="120" height="40" fill="#E32200" onclick="steal()" />'
        b'<image href="https://evil.example.com/pixel.png" width="10" height="10" />'
        b"</svg>"
    )
    cleaned_svg = sanitize_svg_bytes(dirty_svg).decode("utf-8")
    assert "onload" not in cleaned_svg
    assert "onclick" not in cleaned_svg
    assert "https://evil.example.com" not in cleaned_svg
    assert "<rect" in cleaned_svg

    # PNG thumbnail resize & full inspection
    res = inspect_and_validate_upload(png_bytes, filename="brand-logo.png")
    assert res.virus_scan_status == "SCAN_SKIPPED_UNCONFIGURED"
    assert res.thumbnail_png_bytes is not None
    t_mime, _, tw, th = detect_magic_mime_and_dimensions(res.thumbnail_png_bytes)
    assert t_mime == "image/png"
    assert tw == 320 and th == 160

    resized = resize_png_bytes(png_bytes, target_width=64, target_height=32)
    assert resized is not None
    assert detect_magic_mime_and_dimensions(resized)[2:] == (64, 32)
    assert compute_aspect_ratio_label(1080, 1080) == "1:1"
    assert compute_aspect_ratio_label(1080, 1920) == "9:16"


def test_exporters_and_multiplatform_adaptation() -> None:
    canvas = {
        "width": 1080,
        "height": 1080,
        "background": {"color": "#FBF7F1"},
        "elements": [
            {
                "id": "el_logo",
                "type": "logo",
                "x": 60,
                "y": 60,
                "width": 140,
                "height": 80,
                "z_index": 1,
                "opacity": 1.0,
            },
            {
                "id": "el_title",
                "type": "headline",
                "text": "Summer Roast Release",
                "x": 60,
                "y": 240,
                "width": 700,
                "height": 120,
                "font_size": 52,
                "color": "#100D08",
                "z_index": 2,
            },
        ],
    }

    # Server SVG export
    svg_out = render_creative_export(
        canvas, export_format="SVG", target_width=1080, target_height=1080
    )
    assert svg_out.mime_type == "image/svg+xml"
    assert b"<svg" in svg_out.content_bytes
    assert b"Summer Roast Release" in svg_out.content_bytes

    # Server PDF export
    pdf_out = render_creative_export(
        canvas, export_format="PDF", target_width=1080, target_height=1080
    )
    assert pdf_out.mime_type == "application/pdf"
    assert pdf_out.content_bytes.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf_out.content_bytes

    # Server PNG export
    png_out = render_creative_export(
        canvas, export_format="PNG", target_width=200, target_height=200
    )
    assert png_out.mime_type == "image/png"
    assert detect_magic_mime_and_dimensions(png_out.content_bytes) == (
        "image/png",
        "png",
        200,
        200,
    )

    # Server JPEG without client canvas bytes rejects honestly with 422 EXPORT_RENDERER_REQUIRED
    with pytest.raises(ExportRendererRequiredException) as exp_req:
        render_creative_export(canvas, export_format="JPEG", target_width=1080, target_height=1080)
    assert exp_req.value.code == "EXPORT_RENDERER_REQUIRED"
    assert exp_req.value.status_code == 422

    # With valid Canvas-rendered JPEG/WebP bytes, validates magic bytes & returns verified export
    jpeg_bytes = _make_minimal_jpeg_bytes(1080, 1080)
    jpeg_out = render_creative_export(
        canvas,
        export_format="JPEG",
        target_width=1080,
        target_height=1080,
        client_rendered_bytes=jpeg_bytes,
    )
    assert jpeg_out.mime_type == "image/jpeg"
    assert jpeg_out.width == 1080 and jpeg_out.height == 1080

    # Format adaptation from 1:1 square -> 9:16 vertical story flags aspect distortion for manual review
    adapted, needs_review, warnings = adapt_canvas_to_format(
        canvas, target_width=1080, target_height=1920, target_platform="instagram"
    )
    assert adapted["width"] == 1080
    assert adapted["height"] == 1920
    assert adapted["safe_margins"]["top"] > 100
    assert needs_review is True
    assert any("Manual layout review required" in w for w in warnings)

    # Verify presets & 13 template categories exist
    assert len(PLATFORM_FORMAT_CATALOG) >= 11
    assert len(DEFAULT_SYSTEM_TEMPLATES) >= 13
    # Sanity check zlib usage not corrupted in PNG helper
    assert zlib.crc32(png_out.content_bytes[:8]) != 0
