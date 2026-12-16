"""
Pure-Python Secure Media Validation, Sanitization, Metadata Extraction & Variant Processing.
Preserves original uploaded binaries untouched in S3 while generating safe thumbnails/variants.
"""

from __future__ import annotations

import hashlib
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass

from app.core.exceptions import ValidationException

EICAR_SIGNATURE = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"

DANGEROUS_EXTENSIONS = {
    ".exe",
    ".dll",
    ".bat",
    ".cmd",
    ".sh",
    ".ps1",
    ".vbs",
    ".js",
    ".mjs",
    ".php",
    ".py",
    ".rb",
    ".pl",
    ".cgi",
    ".jar",
    ".msi",
    ".scr",
    ".html",
    ".htm",
}

DEFAULT_ALLOWED_MIME_TYPES: tuple[str, ...] = (
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "image/svg+xml",
    "font/woff2",
    "font/ttf",
    "font/otf",
    "application/font-woff2",
    "application/x-font-ttf",
    "application/x-font-opentype",
    "application/pdf",
)


@dataclass(slots=True)
class ProcessedUploadResult:
    """Validated upload metadata and optional sanitized/thumbnail bytes."""

    mime_type: str
    file_type: str
    width: int | None
    height: int | None
    file_size_bytes: int
    sha256_checksum: str
    sanitized_bytes: bytes
    thumbnail_png_bytes: bytes | None
    virus_scan_status: str
    warnings: list[str]


def scan_bytes_with_clamav(raw_bytes: bytes, *, host: str = "localhost", port: int = 3310) -> str:
    """
    Streams raw_bytes to a ClamAV clamd daemon using the zINSTREAM protocol.
    Raises ValidationException if malware is detected, or returns 'CLEAN' / 'SCAN_ERROR'.
    """
    import socket
    import struct

    try:
        with socket.create_connection((host, port), timeout=5) as sock:
            sock.sendall(b"zINSTREAM\x00")
            chunk_size = 65536
            for offset in range(0, len(raw_bytes), chunk_size):
                chunk = raw_bytes[offset : offset + chunk_size]
                sock.sendall(struct.pack("!I", len(chunk)) + chunk)
            sock.sendall(struct.pack("!I", 0))
            response = sock.recv(1024).decode("utf-8", errors="replace").strip("\x00\r\n ")
    except OSError:
        return "SCAN_ERROR"

    if response.endswith("FOUND"):
        raise ValidationException("Upload rejected: malware detected by ClamAV scanner.")
    if response.endswith("OK"):
        return "CLEAN"
    return "SCAN_ERROR"


def scan_upload_security(raw_bytes: bytes, *, filename: str) -> str:
    """
    Lightweight built-in security screening (EICAR + script injection checks).
    Returns honest `SCAN_SKIPPED_UNCONFIGURED` when external AV daemon is absent,
    never falsely claiming full signature-based malware clearance.
    """
    if EICAR_SIGNATURE in raw_bytes:
        raise ValidationException("Upload rejected: malware test signature detected.")
    lower_name = (filename or "").strip().lower()
    for ext in DANGEROUS_EXTENSIONS:
        if lower_name.endswith(ext):
            raise ValidationException(f"Upload rejected: prohibited file extension '{ext}'.")
    return "SCAN_SKIPPED_UNCONFIGURED"


def sanitize_svg_bytes(raw_bytes: bytes) -> bytes:
    """Strips dangerous elements, event handlers, external refs, and script URIs from SVG."""
    text_data = raw_bytes.decode("utf-8", errors="replace")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", text_data, flags=re.IGNORECASE):
        raise ValidationException(
            "SVG rejected: DOCTYPE and XML ENTITY declarations are prohibited."
        )
    if re.search(r"<\s*script\b", text_data, flags=re.IGNORECASE):
        raise ValidationException("SVG rejected: embedded <script> tags are prohibited.")
    if re.search(r"javascript\s*:", text_data, flags=re.IGNORECASE):
        raise ValidationException("SVG rejected: javascript: URIs are prohibited.")

    try:
        root = ET.fromstring(text_data)
    except ET.ParseError as exc:
        raise ValidationException(f"Invalid SVG XML payload: {exc}") from exc

    tag_local = root.tag.rsplit("}", 1)[-1].lower()
    if tag_local != "svg":
        raise ValidationException("Invalid SVG root element.")

    for elem in list(root.iter()):
        for child in list(elem):
            child_tag = child.tag.rsplit("}", 1)[-1].lower()
            if child_tag in ("script", "foreignobject", "iframe", "object", "embed"):
                elem.remove(child)
        for attr_name in list(elem.attrib.keys()):
            attr_local = attr_name.rsplit("}", 1)[-1].lower()
            attr_val = elem.attrib[attr_name].strip()
            if attr_local.startswith("on"):
                del elem.attrib[attr_name]
            elif attr_local in ("href", "xlink:href", "src"):
                lower_val = attr_val.lower()
                if lower_val.startswith(("http://", "https://", "javascript:", "data:text/html")):
                    del elem.attrib[attr_name]

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    return ET.tostring(root, encoding="utf-8", xml_declaration=False)


def _parse_svg_dimensions(svg_bytes: bytes) -> tuple[int | None, int | None]:
    try:
        root = ET.fromstring(svg_bytes.decode("utf-8", errors="replace"))
    except Exception:
        return None, None
    vb = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    if vb:
        parts = re.split(r"[\s,]+", vb.strip())
        if len(parts) == 4:
            try:
                w = int(float(parts[2]))
                h = int(float(parts[3]))
                if w > 0 and h > 0:
                    return w, h
            except ValueError:
                pass
    w_raw = root.attrib.get("width", "")
    h_raw = root.attrib.get("height", "")
    m_w = re.match(r"^(\d+(?:\.\d+)?)", w_raw.strip())
    m_h = re.match(r"^(\d+(?:\.\d+)?)", h_raw.strip())
    if m_w and m_h:
        return max(1, int(float(m_w.group(1)))), max(1, int(float(m_h.group(1))))
    return None, None


def _parse_jpeg_dimensions(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None, None
    idx = 2
    while idx + 4 < len(data):
        if data[idx] != 0xFF:
            idx += 1
            continue
        marker = data[idx + 1]
        idx += 2
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if idx + 2 > len(data):
            break
        seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
        if seg_len < 2 or idx + seg_len > len(data):
            break
        if marker in (0xC0, 0xC1, 0xC2, 0xC3) and seg_len >= 7:
            h, w = struct.unpack(">HH", data[idx + 3 : idx + 7])
            return int(w), int(h)
        idx += seg_len
    return None, None


def _parse_webp_dimensions(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None, None
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        w = 1 + int.from_bytes(data[24:27], "little")
        h = 1 + int.from_bytes(data[27:30], "little")
        return w, h
    if chunk == b"VP8L" and len(data) >= 25:
        bits = int.from_bytes(data[21:25], "little")
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        return w, h
    if chunk == b"VP8 " and len(data) >= 30:
        w, h = struct.unpack("<HH", data[26:30])
        return int(w & 0x3FFF), int(h & 0x3FFF)
    return None, None


def detect_magic_mime_and_dimensions(
    raw_bytes: bytes, *, declared_mime: str | None = None
) -> tuple[str, str, int | None, int | None]:
    """Identifies actual file format from magic bytes and parses dimensions safely."""
    if len(raw_bytes) >= 24 and raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", raw_bytes[16:24])
        return "image/png", "png", int(w), int(h)
    if len(raw_bytes) >= 3 and raw_bytes[:3] == b"\xff\xd8\xff":
        w, h = _parse_jpeg_dimensions(raw_bytes)
        return "image/jpeg", "jpeg", w, h
    if len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        w, h = _parse_webp_dimensions(raw_bytes)
        return "image/webp", "webp", w, h
    if len(raw_bytes) >= 10 and raw_bytes[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", raw_bytes[6:10])
        return "image/gif", "gif", int(w), int(h)
    if len(raw_bytes) >= 5 and raw_bytes[:5] == b"%PDF-":
        return "application/pdf", "pdf", None, None
    if len(raw_bytes) >= 4 and raw_bytes[:4] == b"wOF2":
        return "font/woff2", "woff2", None, None
    if len(raw_bytes) >= 4 and raw_bytes[:4] in (b"\x00\x01\x00\x00", b"true"):
        return "font/ttf", "ttf", None, None
    if len(raw_bytes) >= 4 and raw_bytes[:4] == b"OTTO":
        return "font/otf", "otf", None, None

    head_text = raw_bytes[:1024].decode("utf-8", errors="ignore").lstrip()
    if head_text.startswith("<svg") or (
        head_text.startswith("<?xml") and "<svg" in head_text[:500].lower()
    ):
        w, h = _parse_svg_dimensions(raw_bytes)
        return "image/svg+xml", "svg", w, h

    if declared_mime and declared_mime.lower() == "image/svg+xml" and "<svg" in head_text.lower():
        w, h = _parse_svg_dimensions(raw_bytes)
        return "image/svg+xml", "svg", w, h

    raise ValidationException(
        "Unsupported or unrecognized file binary signature. Upload a valid PNG, JPEG, WebP, GIF, SVG, PDF, WOFF2, TTF, or OTF file."
    )


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _encode_png_rgb(width: int, height: int, pixels: bytes, *, has_alpha: bool = False) -> bytes:
    color_type = 6 if has_alpha else 2
    bpp = 4 if has_alpha else 3
    stride = width * bpp
    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)
        start = y * stride
        scanlines.extend(pixels[start : start + stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    idat = zlib.compress(bytes(scanlines), level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def resize_png_bytes(png_bytes: bytes, *, target_width: int, target_height: int) -> bytes | None:
    """Pure-Python PNG decoder + nearest-neighbor resizer for 8-bit RGB/RGBA PNGs."""
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    w = h = bit_depth = color_type = 0
    idat_parts: list[bytes] = []
    while pos + 8 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        data = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR" and len(data) >= 13:
            w, h, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", data[:13]
            )
            if interlace != 0 or bit_depth != 8 or color_type not in (2, 6):
                return None
        elif ctype == b"IDAT":
            idat_parts.append(data)
        elif ctype == b"IEND":
            break

    if w <= 0 or h <= 0 or not idat_parts:
        return None
    try:
        raw = zlib.decompress(b"".join(idat_parts))
    except Exception:
        return None

    bpp = 4 if color_type == 6 else 3
    stride = w * bpp
    expected_len = h * (1 + stride)
    if len(raw) < expected_len:
        return None

    decoded = bytearray(h * stride)
    for y in range(h):
        row_in_start = y * (1 + stride)
        ftype = raw[row_in_start]
        row_out_start = y * stride
        prev_out_start = (y - 1) * stride
        for x in range(stride):
            val = raw[row_in_start + 1 + x]
            a = decoded[row_out_start + x - bpp] if x >= bpp else 0
            b = decoded[prev_out_start + x] if y > 0 else 0
            c = decoded[prev_out_start + x - bpp] if (y > 0 and x >= bpp) else 0
            if ftype == 1:
                val = (val + a) & 0xFF
            elif ftype == 2:
                val = (val + b) & 0xFF
            elif ftype == 3:
                val = (val + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                val = (val + _paeth(a, b, c)) & 0xFF
            decoded[row_out_start + x] = val

    tw = max(8, min(2048, target_width))
    th = max(8, min(2048, target_height))
    out_pixels = bytearray(tw * th * bpp)
    for ny in range(th):
        sy = min(h - 1, (ny * h) // th)
        src_row = sy * stride
        dst_row = ny * tw * bpp
        for nx in range(tw):
            sx = min(w - 1, (nx * w) // tw)
            s_idx = src_row + sx * bpp
            d_idx = dst_row + nx * bpp
            out_pixels[d_idx : d_idx + bpp] = decoded[s_idx : s_idx + bpp]

    return _encode_png_rgb(tw, th, bytes(out_pixels), has_alpha=(bpp == 4))


def generate_solid_badge_png(
    width: int = 160, height: int = 160, *, rgb: tuple[int, int, int] = (227, 34, 0)
) -> bytes:
    """Generates a deterministic compact RGB PNG thumbnail/fallback badge."""
    tw = max(8, min(512, width))
    th = max(8, min(512, height))
    row = bytes(rgb) * tw
    return _encode_png_rgb(tw, th, row * th, has_alpha=False)


def inspect_and_validate_upload(
    raw_bytes: bytes,
    *,
    filename: str,
    declared_mime: str | None = None,
    allowed_mime_types: list[str] | tuple[str, ...] | None = None,
    max_size_bytes: int = 25 * 1024 * 1024,
) -> ProcessedUploadResult:
    """Full upload validation, malware screening, SVG sanitization, dimension parsing, and thumbnailing."""
    if not raw_bytes:
        raise ValidationException("Uploaded file payload is empty.")
    if len(raw_bytes) > max_size_bytes:
        raise ValidationException(
            f"Uploaded file ({len(raw_bytes)} bytes) exceeds max allowed size ({max_size_bytes} bytes)."
        )

    scan_status = scan_upload_security(raw_bytes, filename=filename)
    detected_mime, file_type, width, height = detect_magic_mime_and_dimensions(
        raw_bytes, declared_mime=declared_mime
    )

    allow_set = {m.lower() for m in (allowed_mime_types or DEFAULT_ALLOWED_MIME_TYPES)}
    if detected_mime.lower() not in allow_set:
        raise ValidationException(
            f"Detected file type '{detected_mime}' is not permitted by organization upload policy."
        )

    warnings: list[str] = []
    processed_bytes = raw_bytes
    if detected_mime == "image/svg+xml":
        processed_bytes = sanitize_svg_bytes(raw_bytes)
        if width is None or height is None:
            width, height = _parse_svg_dimensions(processed_bytes)

    thumb_bytes: bytes | None = None
    if detected_mime == "image/png":
        tw = 320
        th = max(32, int((height / width) * 320)) if (width and height and width > 0) else 320
        th = min(480, th)
        thumb_bytes = resize_png_bytes(processed_bytes, target_width=tw, target_height=th)
        if thumb_bytes is None:
            warnings.append(
                "Thumbnail resize skipped for interlaced/indexed PNG; original preserved."
            )

    sha256_hex = hashlib.sha256(processed_bytes).hexdigest()
    return ProcessedUploadResult(
        mime_type=detected_mime,
        file_type=file_type,
        width=width,
        height=height,
        file_size_bytes=len(processed_bytes),
        sha256_checksum=sha256_hex,
        sanitized_bytes=processed_bytes,
        thumbnail_png_bytes=thumb_bytes,
        virus_scan_status=scan_status,
        warnings=warnings,
    )


def compute_aspect_ratio_label(width: int, height: int) -> str:
    if width <= 0 or height <= 0:
        return "1:1"
    from math import gcd

    g = gcd(width, height)
    rw, rh = width // g, height // g
    if rw <= 25 and rh <= 25:
        return f"{rw}:{rh}"
    ratio = width / height
    for label, val in (
        ("1:1", 1.0),
        ("4:5", 0.8),
        ("9:16", 9 / 16),
        ("16:9", 16 / 9),
        ("2:3", 2 / 3),
        ("3:2", 1.5),
        ("21:9", 21 / 9),
    ):
        if abs(ratio - val) <= 0.04:
            return label
    return f"{width}:{height}"


def parse_hex_rgb(
    hex_color: str | None, fallback: tuple[int, int, int] = (255, 255, 255)
) -> tuple[int, int, int]:
    if not hex_color:
        return fallback
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        return fallback
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return fallback
