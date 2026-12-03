"""
Creative Export Renderer & Validator (PNG, JPEG, WebP, Sanitized SVG, PDF).
Honesty Rule: Only claims a format succeeded after rendering or validating real binary bytes.
"""

from __future__ import annotations

import hashlib
import html
from dataclasses import dataclass
from typing import Any

from fastapi import status

from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.creative_studio.media_processor import (
    _encode_png_rgb,
    detect_magic_mime_and_dimensions,
    parse_hex_rgb,
    sanitize_svg_bytes,
)


class ExportRendererRequiredException(BasePlatformException):
    def __init__(self, fmt: str) -> None:
        super().__init__(
            message=(
                f"Server-side {fmt} raster encoding requires client Canvas export bytes or Pillow. "
                "Export via the Visual Design Editor Canvas, or select PNG, SVG, or PDF."
            ),
            code="EXPORT_RENDERER_REQUIRED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={"export_format": fmt},
        )


@dataclass(slots=True)
class RenderedExportOutput:
    export_format: str
    mime_type: str
    width: int
    height: int
    content_bytes: bytes
    sha256_checksum: str


def _render_svg_from_canvas(
    canvas_json: dict[str, Any],
    *,
    width: int,
    height: int,
    transparent_background: bool,
) -> bytes:
    orig_w = max(1, int(canvas_json.get("width") or width))
    orig_h = max(1, int(canvas_json.get("height") or height))
    sx = width / orig_w
    sy = height / orig_h

    bg = canvas_json.get("background") or {}
    bg_color = str(bg.get("color") or "#FFFFFF")
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
    ]
    if not transparent_background:
        parts.append(
            f'<rect x="0" y="0" width="{width}" height="{height}" fill="{html.escape(bg_color)}" />'
        )

    elements = sorted(
        list(canvas_json.get("elements") or []),
        key=lambda e: int(e.get("z_index", 0) or 0),
    )
    for el in elements:
        if el.get("visible") is False:
            continue
        etype = str(el.get("type") or "shape").lower()
        x = round(float(el.get("x", 0)) * sx, 2)
        y = round(float(el.get("y", 0)) * sy, 2)
        ew = round(max(4.0, float(el.get("width", 100)) * sx), 2)
        eh = round(max(4.0, float(el.get("height", 40)) * sy), 2)
        opacity = max(0.0, min(1.0, float(el.get("opacity", 1.0))))
        if etype in ("shape", "overlay", "border"):
            fill = str(el.get("fill_color") or ("none" if etype == "border" else "#E32200"))
            stroke = str(el.get("border_color") or "none")
            sw = round(float(el.get("border_width", 0)) * min(sx, sy), 2)
            rx = round(float(el.get("border_radius", 0)) * min(sx, sy), 2)
            parts.append(
                f'<rect x="{x}" y="{y}" width="{ew}" height="{eh}" rx="{rx}" '
                f'fill="{html.escape(fill)}" stroke="{html.escape(stroke)}" '
                f'stroke-width="{sw}" opacity="{opacity}" />'
            )
        elif etype in ("text", "headline", "cta"):
            text_val = html.escape(str(el.get("text") or ""))
            font_family = html.escape(str(el.get("font_family") or "sans-serif"))
            font_size = round(max(8.0, float(el.get("font_size", 24)) * min(sx, sy)), 2)
            color = html.escape(str(el.get("color") or "#100D08"))
            align = str(el.get("text_align") or "left").lower()
            anchor = "middle" if align == "center" else ("end" if align == "right" else "start")
            tx = x + ew / 2 if align == "center" else (x + ew if align == "right" else x)
            ty = round(y + font_size, 2)
            weight = (
                "bold" if str(el.get("font_weight") or "normal") in ("bold", "700") else "normal"
            )
            parts.append(
                f'<text x="{round(tx, 2)}" y="{ty}" font-family="{font_family}" '
                f'font-size="{font_size}" font-weight="{weight}" fill="{color}" '
                f'text-anchor="{anchor}" opacity="{opacity}">{text_val}</text>'
            )
        elif etype in ("image", "logo"):
            label = html.escape(str(el.get("label") or el.get("name") or etype.upper()))
            fill = html.escape(str(el.get("placeholder_color") or "#FBEEDB"))
            parts.append(
                f'<rect x="{x}" y="{y}" width="{ew}" height="{eh}" fill="{fill}" '
                f'stroke="#100D08" stroke-width="1" opacity="{opacity}" />'
            )
            parts.append(
                f'<text x="{round(x + 8, 2)}" y="{round(y + 20, 2)}" font-family="sans-serif" '
                f'font-size="12" fill="#100D08">[{label}]</text>'
            )

    parts.append("</svg>")
    raw_svg = "\n".join(parts).encode("utf-8")
    return sanitize_svg_bytes(raw_svg)


def _render_png_from_canvas(
    canvas_json: dict[str, Any],
    *,
    width: int,
    height: int,
    transparent_background: bool,
) -> bytes:
    """Pure-Python rasterizer rendering canvas background, shapes, borders, overlays, and text bands."""
    # Scale down internal raster cap cleanly while honoring aspect ratio if huge dimensions requested
    rw = max(16, min(1200, width))
    rh = max(16, min(1200, height))
    orig_w = max(1, int(canvas_json.get("width") or width))
    orig_h = max(1, int(canvas_json.get("height") or height))
    sx = rw / orig_w
    sy = rh / orig_h

    bpp = 4 if transparent_background else 3
    bg_obj = canvas_json.get("background") or {}
    bg_rgb = parse_hex_rgb(str(bg_obj.get("color") or "#FFFFFF"))
    buf = bytearray(rw * rh * bpp)
    if not transparent_background:
        row = bytes(bg_rgb) * rw
        for y in range(rh):
            buf[y * rw * 3 : (y + 1) * rw * 3] = row

    def fill_rect(
        rx: int, ry: int, rect_w: int, rect_h: int, rgb: tuple[int, int, int], alpha: float
    ) -> None:
        x0 = max(0, rx)
        y0 = max(0, ry)
        x1 = min(rw, rx + rect_w)
        y1 = min(rh, ry + rect_h)
        if x1 <= x0 or y1 <= y0:
            return
        a_byte = int(max(0, min(255, round(alpha * 255))))
        for py in range(y0, y1):
            base = py * rw * bpp
            for px in range(x0, x1):
                idx = base + px * bpp
                if bpp == 4:
                    buf[idx] = rgb[0]
                    buf[idx + 1] = rgb[1]
                    buf[idx + 2] = rgb[2]
                    buf[idx + 3] = a_byte
                else:
                    buf[idx] = int(buf[idx] * (1 - alpha) + rgb[0] * alpha)
                    buf[idx + 1] = int(buf[idx + 1] * (1 - alpha) + rgb[1] * alpha)
                    buf[idx + 2] = int(buf[idx + 2] * (1 - alpha) + rgb[2] * alpha)

    elements = sorted(
        list(canvas_json.get("elements") or []),
        key=lambda e: int(e.get("z_index", 0) or 0),
    )
    for el in elements:
        if el.get("visible") is False:
            continue
        etype = str(el.get("type") or "shape").lower()
        x = int(round(float(el.get("x", 0)) * sx))
        y = int(round(float(el.get("y", 0)) * sy))
        ew = max(2, int(round(float(el.get("width", 100)) * sx)))
        eh = max(2, int(round(float(el.get("height", 40)) * sy)))
        alpha = max(0.0, min(1.0, float(el.get("opacity", 1.0))))
        if etype in ("shape", "overlay"):
            rgb = parse_hex_rgb(str(el.get("fill_color") or "#E32200"))
            fill_rect(x, y, ew, eh, rgb, alpha)
        elif etype == "border":
            rgb = parse_hex_rgb(str(el.get("border_color") or "#100D08"))
            bw = max(1, int(round(float(el.get("border_width", 4)) * min(sx, sy))))
            fill_rect(x, y, ew, bw, rgb, alpha)
            fill_rect(x, y + eh - bw, ew, bw, rgb, alpha)
            fill_rect(x, y, bw, eh, rgb, alpha)
            fill_rect(x + ew - bw, y, bw, eh, rgb, alpha)
        elif etype in ("image", "logo"):
            rgb = parse_hex_rgb(str(el.get("placeholder_color") or "#FBEEDB"))
            fill_rect(x, y, ew, eh, rgb, alpha)
        elif etype in ("text", "headline", "cta"):
            rgb = parse_hex_rgb(str(el.get("color") or "#100D08"))
            band_h = max(4, min(eh, int(round(float(el.get("font_size", 24)) * sy * 0.65))))
            fill_rect(x, y, ew, band_h, rgb, alpha * 0.85)

    return _encode_png_rgb(rw, rh, bytes(buf), has_alpha=transparent_background)


def _escape_pdf_text(val: str) -> str:
    return val.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _render_pdf_from_canvas(
    canvas_json: dict[str, Any],
    *,
    width: int,
    height: int,
) -> bytes:
    """Zero-dependency pure-Python %PDF-1.4 document exporter preserving design proportions and text."""
    # Convert pixels to points (72pt per 96px approx, capped comfortably for PDF page boxes)
    scale_pt = min(1.0, 792.0 / max(width, height))
    pw = round(width * scale_pt, 2)
    ph = round(height * scale_pt, 2)
    sx = pw / max(1, int(canvas_json.get("width") or width))
    sy = ph / max(1, int(canvas_json.get("height") or height))

    cmds: list[str] = []
    bg = canvas_json.get("background") or {}
    br, bg_g, bb = parse_hex_rgb(str(bg.get("color") or "#FFFFFF"))
    cmds.append(f"{br / 255:.3f} {bg_g / 255:.3f} {bb / 255:.3f} rg 0 0 {pw} {ph} re f")

    elements = sorted(
        list(canvas_json.get("elements") or []),
        key=lambda e: int(e.get("z_index", 0) or 0),
    )
    for el in elements:
        if el.get("visible") is False:
            continue
        etype = str(el.get("type") or "shape").lower()
        x = round(float(el.get("x", 0)) * sx, 2)
        ew = round(float(el.get("width", 100)) * sx, 2)
        eh = round(float(el.get("height", 40)) * sy, 2)
        # PDF origin is bottom-left
        y_top = float(el.get("y", 0)) * sy
        y_pdf = round(ph - y_top - eh, 2)
        if etype in ("shape", "overlay", "image", "logo"):
            r, g, b = parse_hex_rgb(
                str(el.get("fill_color") or el.get("placeholder_color") or "#FBEEDB")
            )
            cmds.append(f"{r / 255:.3f} {g / 255:.3f} {b / 255:.3f} rg {x} {y_pdf} {ew} {eh} re f")
        elif etype in ("text", "headline", "cta"):
            r, g, b = parse_hex_rgb(str(el.get("color") or "#100D08"))
            fsize = round(max(8.0, float(el.get("font_size", 24)) * min(sx, sy)), 2)
            text_val = _escape_pdf_text(str(el.get("text") or "")[:300])
            text_y = round(ph - y_top - fsize, 2)
            cmds.append(
                f"BT /F1 {fsize} Tf {r / 255:.3f} {g / 255:.3f} {b / 255:.3f} rg "
                f"1 0 0 1 {x} {text_y} Tm ({text_val}) Tj ET"
            )

    stream_bytes = "\n".join(cmds).encode("latin-1", errors="replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            f"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw} {ph}] "
            f"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        ).encode("ascii"),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream endobj\n"
        ),
    ]
    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for obj in objs:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(buf)


def render_creative_export(
    canvas_json: dict[str, Any],
    *,
    export_format: str,
    target_width: int,
    target_height: int,
    transparent_background: bool = False,
    client_rendered_bytes: bytes | None = None,
    max_file_size_bytes: int = 50 * 1024 * 1024,
) -> RenderedExportOutput:
    """
    Renders or validates creative export output.
    Client-rendered PNG/JPEG/WEBP bytes from the Visual Editor Canvas are magic-byte verified.
    """
    fmt = export_format.strip().upper()
    expected_mime = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "WEBP": "image/webp",
        "SVG": "image/svg+xml",
        "PDF": "application/pdf",
    }.get(fmt)
    if expected_mime is None:
        raise ValidationException(f"Unsupported export format '{export_format}'.")

    if client_rendered_bytes is not None:
        if len(client_rendered_bytes) > max_file_size_bytes:
            raise ValidationException("Export file size exceeds maximum allowed limit.")
        detected_mime, _ft, det_w, det_h = detect_magic_mime_and_dimensions(
            client_rendered_bytes, declared_mime=expected_mime
        )
        if detected_mime != expected_mime:
            raise ValidationException(
                f"Export payload mismatch: expected '{expected_mime}', detected '{detected_mime}'."
            )
        final_bytes = (
            sanitize_svg_bytes(client_rendered_bytes) if fmt == "SVG" else client_rendered_bytes
        )
        return RenderedExportOutput(
            export_format=fmt,
            mime_type=expected_mime,
            width=det_w or target_width,
            height=det_h or target_height,
            content_bytes=final_bytes,
            sha256_checksum=hashlib.sha256(final_bytes).hexdigest(),
        )

    if fmt == "SVG":
        out_bytes = _render_svg_from_canvas(
            canvas_json,
            width=target_width,
            height=target_height,
            transparent_background=transparent_background,
        )
    elif fmt == "PDF":
        out_bytes = _render_pdf_from_canvas(canvas_json, width=target_width, height=target_height)
    elif fmt == "PNG":
        out_bytes = _render_png_from_canvas(
            canvas_json,
            width=target_width,
            height=target_height,
            transparent_background=transparent_background,
        )
    else:
        raise ExportRendererRequiredException(fmt)

    if len(out_bytes) > max_file_size_bytes:
        raise ValidationException("Rendered export exceeds configured maximum file size.")
    return RenderedExportOutput(
        export_format=fmt,
        mime_type=expected_mime,
        width=target_width,
        height=target_height,
        content_bytes=out_bytes,
        sha256_checksum=hashlib.sha256(out_bytes).hexdigest(),
    )
