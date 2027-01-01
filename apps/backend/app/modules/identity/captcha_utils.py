"""
Enterprise SVG + Formant Speech WAV CAPTCHA Generator & Verifier.
Zero external network dependencies; matches global-business-suite CAPTCHA UX.
"""

import base64
import hashlib
import hmac
import math
import os
import secrets
import shutil
import string
import struct
import subprocess
import tempfile
import time
import uuid
import zlib
from xml.sax.saxutils import escape

_CHARSET = "".join(
    ch for ch in (string.ascii_uppercase + string.ascii_lowercase + "23456789") if ch not in "OIl"
)

_PHONETIC_PROFILES: dict[str, tuple[int, int, int, int]] = {
    "A": (155, 480, 2050, 2850),
    "B": (145, 280, 2250, 2900),
    "C": (160, 280, 2250, 2900),
    "D": (150, 280, 2250, 2900),
    "E": (165, 270, 2300, 3000),
    "F": (150, 520, 1750, 2700),
    "G": (145, 280, 2250, 2900),
    "H": (155, 480, 2050, 2850),
    "J": (150, 480, 2050, 2850),
    "K": (145, 480, 2050, 2850),
    "L": (150, 500, 1750, 2700),
    "M": (140, 300, 1200, 2500),
    "N": (140, 320, 1500, 2500),
    "P": (150, 280, 2250, 2900),
    "Q": (145, 320, 2100, 2800),
    "R": (145, 730, 1200, 1650),
    "S": (155, 500, 1750, 2700),
    "T": (150, 280, 2250, 2900),
    "U": (150, 320, 2100, 2800),
    "V": (145, 280, 2250, 2900),
    "W": (145, 450, 1100, 2400),
    "X": (155, 500, 1750, 2700),
    "Y": (150, 320, 2100, 2800),
    "Z": (145, 280, 2250, 2900),
    "2": (145, 350, 900, 2400),
    "3": (150, 280, 2250, 2900),
    "4": (145, 520, 1100, 2500),
    "5": (150, 730, 1250, 2600),
    "6": (155, 400, 1900, 2700),
    "7": (150, 500, 1750, 2700),
    "8": (155, 480, 2050, 2850),
    "9": (140, 730, 1250, 2600),
}

_INK_COLORS = ("#0F172A", "#0F766E", "#9A3412", "#1E3A8A", "#6B21A8", "#991B1B")

_DIGIT_WORDS: dict[str, str] = {
    "0": "zero",
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
}


def generate_captcha_text(length: int = 6) -> str:
    return "".join(secrets.choice(_CHARSET) for _ in range(length))


def render_captcha_svg(text: str) -> str:
    """Renders a distorted alphanumeric SVG with noise lines and dots."""
    width, height = 220, 64
    lines: list[str] = []
    for _ in range(6):
        x1, y1 = secrets.randbelow(width), secrets.randbelow(height)
        x2, y2 = secrets.randbelow(width), secrets.randbelow(height)
        color = secrets.choice(_INK_COLORS)
        lines.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{color}" stroke-width="1.3" opacity="0.35" />'
        )
    dots: list[str] = []
    for _ in range(18):
        cx, cy = secrets.randbelow(width), secrets.randbelow(height)
        color = secrets.choice(_INK_COLORS)
        dots.append(f'<circle cx="{cx}" cy="{cy}" r="1.4" fill="{color}" opacity="0.35" />')

    chars: list[str] = []
    step = 30
    start_x = 22
    for idx, ch in enumerate(text):
        x = start_x + idx * step + (secrets.randbelow(5) - 2)
        y = 42 + (secrets.randbelow(9) - 4)
        angle = secrets.randbelow(36) - 18
        color = secrets.choice(_INK_COLORS)
        chars.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-family="monospace, sans-serif" '
            f'font-size="28" font-weight="800" transform="rotate({angle} {x} {y})">'
            f"{escape(ch)}</text>"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Security CAPTCHA image">'
        f'<rect width="100%" height="100%" rx="8" fill="#F0FDFA" />'
        f"{''.join(lines)}{''.join(dots)}{''.join(chars)}</svg>"
    )


_GLYPHS_5X7: dict[str, tuple[str, ...]] = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".####"),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", ".#.#.", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "a": (".....", ".....", ".###.", "....#", ".####", "#...#", ".####"),
    "b": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    "c": (".....", ".....", ".####", "#....", "#....", "#....", ".####"),
    "d": ("....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"),
    "e": (".....", ".....", ".###.", "#...#", "#####", "#....", ".####"),
    "f": ("..###", ".#...", "####.", ".#...", ".#...", ".#...", ".#..."),
    "g": (".....", ".####", "#...#", "#...#", ".####", "....#", ".###."),
    "h": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "i": ("..#..", ".....", ".##..", "..#..", "..#..", "..#..", ".###."),
    "j": ("...#.", ".....", "..##.", "...#.", "...#.", "#..#.", ".##.."),
    "k": ("#....", "#...#", "#..#.", "###..", "#.#..", "#..#.", "#...#"),
    "l": (".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "m": (".....", ".....", "##.#.", "#.#.#", "#.#.#", "#...#", "#...#"),
    "n": (".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "o": (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    "p": (".....", "####.", "#...#", "#...#", "####.", "#....", "#...."),
    "q": (".....", ".####", "#...#", "#...#", ".####", "....#", "....#"),
    "r": (".....", ".....", "#.###", "##...", "#....", "#....", "#...."),
    "s": (".....", ".....", ".####", "#....", ".###.", "....#", "####."),
    "t": (".#...", ".#...", "####.", ".#...", ".#...", ".#..#", "..##."),
    "u": (".....", ".....", "#...#", "#...#", "#...#", "#..##", ".##.#"),
    "v": (".....", ".....", "#...#", "#...#", ".#.#.", ".#.#.", "..#.."),
    "w": (".....", ".....", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "x": (".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"),
    "y": (".....", "#...#", "#...#", "#...#", ".####", "....#", ".###."),
    "z": (".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"),
    "0": (".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
}


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    cleaned = color.lstrip("#")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def render_captcha_png(text: str) -> bytes:
    """Renders a crisp, distorted RGB PNG CAPTCHA using only Python stdlib (no Pillow)."""
    width, height = 220, 64
    bg = _hex_to_rgb("#F0FDFA")
    pixels = bytearray(bg) * (width * height)

    def set_px(x: int, y: int, rgb: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            idx = (y * width + x) * 3
            pixels[idx] = rgb[0]
            pixels[idx + 1] = rgb[1]
            pixels[idx + 2] = rgb[2]

    def draw_line(x0: int, y0: int, x1: int, y1: int, rgb: tuple[int, int, int]) -> None:
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            px = round(x0 + (x1 - x0) * i / steps)
            py = round(y0 + (y1 - y0) * i / steps)
            # Blend softly against background so noise does not obscure character case
            if 0 <= px < width and 0 <= py < height:
                idx = (py * width + px) * 3
                pixels[idx] = (pixels[idx] * 2 + rgb[0]) // 3
                pixels[idx + 1] = (pixels[idx + 1] * 2 + rgb[1]) // 3
                pixels[idx + 2] = (pixels[idx + 2] * 2 + rgb[2]) // 3

    for _ in range(5):
        color = _hex_to_rgb(secrets.choice(_INK_COLORS))
        draw_line(
            secrets.randbelow(width),
            secrets.randbelow(height),
            secrets.randbelow(width),
            secrets.randbelow(height),
            color,
        )

    for _ in range(28):
        color = _hex_to_rgb(secrets.choice(_INK_COLORS))
        cx, cy = secrets.randbelow(width - 2), secrets.randbelow(height - 2)
        for dx in (0, 1):
            for dy in (0, 1):
                set_px(cx + dx, cy + dy, color)

    scale = 4
    slot_step = max(24, min(32, (width - 28) // max(len(text), 1)))
    total_w = len(text) * slot_step
    start_x = max(12, (width - total_w) // 2 + 2)
    for idx, ch in enumerate(text):
        glyph = _GLYPHS_5X7.get(ch)
        if not glyph:
            continue
        rgb = _hex_to_rgb(secrets.choice(_INK_COLORS))
        base_x = start_x + idx * slot_step + (secrets.randbelow(3) - 1)
        base_y = 18 + (secrets.randbelow(9) - 4)
        for row_i, row in enumerate(glyph):
            for col_i, bit in enumerate(row):
                if bit != "#":
                    continue
                for dy in range(scale):
                    for dx in range(scale):
                        set_px(base_x + col_i * scale + dx, base_y + row_i * scale + dy, rgb)

    raw_rows = bytearray()
    stride = width * 3
    for y in range(height):
        raw_rows.append(0)
        start = y * stride
        raw_rows.extend(pixels[start : start + stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw_rows), level=6))
        + _png_chunk(b"IEND", b"")
    )


def spoken_captcha_phrase(text: str) -> str:
    """
    Formats exact spoken reading for a CAPTCHA string preserving character order and case.

    Examples:
      - "Ad4gP" -> "Capital A, d, four, g, capital P."
      - "aB7xK" -> "a, capital B, seven, x, capital K."
      - "M9pQr" -> "Capital M, nine, p, capital Q, r."
      - "zT4N2" -> "z, capital T, four, capital N, two."
    """
    parts: list[str] = []
    for ch in text.strip():
        if ch in _DIGIT_WORDS:
            parts.append(_DIGIT_WORDS[ch])
        elif ch.isupper():
            parts.append(f"capital {ch}")
        elif ch.islower():
            parts.append(ch)
        else:
            parts.append(ch)
    if not parts:
        return ""
    if parts[0].startswith("capital "):
        parts[0] = "Capital " + parts[0][len("capital ") :]
    return ", ".join(parts) + "."


def _spoken_captcha_phrase(text: str) -> str:
    return spoken_captcha_phrase(text)


def generate_captcha_wav(text: str) -> bytes:
    """
    Synthesizes brisk, natural Indian-English cadence WAV audio using an exact
    seekable WAV output file (espeak-ng / Windows SAPI `en-IN`) with fast PCM fallback.
    """
    phrase = spoken_captcha_phrase(text)
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if espeak:
        for voice in ("en-gb-x-rp+m3", "en-gb", "en"):
            tmp_path: str | None = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                    tmp_path = tf.name
                subprocess.run(
                    [espeak, "-w", tmp_path, "-v", voice, "-s", "185", "-p", "54", "-g", "1", phrase],
                    capture_output=True,
                    timeout=5,
                    check=True,
                )
                with open(tmp_path, "rb") as f:
                    wav_bytes = f.read()
                if wav_bytes.startswith(b"RIFF") and len(wav_bytes) > 1000:
                    return wav_bytes
            except Exception:
                pass
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

    if os.name == "nt":
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                tmp_path = tf.name
            safe_phrase = phrase.replace("'", "")
            ps_cmd = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$inVoice = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -eq 'en-IN' } | Select-Object -First 1; "
                "if ($inVoice) { $s.SelectVoice($inVoice.VoiceInfo.Name) }; "
                "$s.Rate = 2; "
                f"$s.SetOutputToWaveFile('{tmp_path}'); "
                f"$s.Speak('{safe_phrase}'); "
                "$s.Dispose()"
            )
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                capture_output=True,
                timeout=8,
                check=True,
            )
            with open(tmp_path, "rb") as f:
                wav_bytes = f.read()
            if wav_bytes.startswith(b"RIFF") and len(wav_bytes) > 1000:
                return wav_bytes
        except Exception:
            pass
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    sample_rate = 16000
    char_samples = int(sample_rate * 0.16)
    pause_samples = int(sample_rate * 0.05)
    pcm = bytearray()

    for ch in text.upper():
        f0, f1, f2, _ = _PHONETIC_PROFILES.get(ch, (150, 480, 1800, 2600))
        for i in range(char_samples):
            t = i / sample_rate
            env = math.sin(math.pi * i / char_samples)
            val = (
                0.50 * math.sin(2 * math.pi * f0 * t)
                + 0.30 * math.sin(2 * math.pi * f1 * t)
                + 0.20 * math.sin(2 * math.pi * f2 * t)
            ) * env
            sample = max(-32767, min(32767, int(val * 16000)))
            pcm.extend(struct.pack("<h", sample))
        pcm.extend(b"\x00\x00" * pause_samples)

    data_size = len(pcm)
    header = struct.pack(
        "<4sI4s4sI" + "HH" + "II" + "HH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM
        1,  # mono
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        data_size,
    )
    return bytes(header) + bytes(pcm)


def sign_opaque_captcha_handle(
    secret_key: str,
    challenge_id: str,
    ttl_seconds: int = 300,
    purpose: str = "challenge",
) -> str:
    """Signs an opaque handle containing NO plaintext CAPTCHA answer."""
    exp = int(time.time()) + ttl_seconds
    payload = f"{purpose}:{challenge_id}:{exp}".encode("utf-8")
    sig = hmac.new(secret_key.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    raw = f"{purpose}:{challenge_id}:{exp}:{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_opaque_captcha_handle(
    secret_key: str,
    token: str,
    expected_purpose: str = "challenge",
) -> tuple[bool, str]:
    """Verifies an opaque handle signature & expiry and returns (valid, challenge_id)."""
    try:
        decoded = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        purpose, challenge_id, exp_str, sig = decoded.split(":", 3)
        exp = int(exp_str)
    except Exception:
        return False, ""
    if purpose != expected_purpose or exp < int(time.time()) or not challenge_id:
        return False, ""
    payload = f"{purpose}:{challenge_id}:{exp}".encode("utf-8")
    expected_sig = hmac.new(secret_key.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, sig):
        return False, ""
    return True, challenge_id


def sign_captcha_token(secret_key: str, text: str, ttl_seconds: int = 300) -> tuple[str, str]:
    challenge_id = str(uuid.uuid4())
    exp = int(time.time()) + ttl_seconds
    exact_text = text.strip()
    payload = f"{challenge_id}:{exp}:{exact_text}".encode("utf-8")
    sig = hmac.new(secret_key.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    raw = f"{challenge_id}:{exp}:{exact_text}:{sig}".encode("utf-8")
    return challenge_id, base64.urlsafe_b64encode(raw).decode("ascii")


def decode_and_verify_captcha_token(
    secret_key: str, token: str, answer: str | None = None
) -> tuple[bool, str]:
    try:
        decoded = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        challenge_id, exp_str, expected_text, sig = decoded.split(":", 3)
        exp = int(exp_str)
    except Exception:
        return False, ""
    if exp < int(time.time()):
        return False, ""
    payload = f"{challenge_id}:{exp}:{expected_text}".encode("utf-8")
    expected_sig = hmac.new(secret_key.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, sig):
        return False, ""
    if answer is not None and not hmac.compare_digest(expected_text, answer.strip()):
        return False, expected_text
    return True, expected_text
