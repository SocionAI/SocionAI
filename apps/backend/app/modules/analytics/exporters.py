"""
Zero-Dependency Enterprise BI Report Exporters (PDF, XLSX, CSV) with Formula-Injection Hardening.
Uses Python standard library (`csv`, `io`, `zipfile`, `xml.sax.saxutils`) without external packages.
"""

from __future__ import annotations

import csv
import hashlib
import io
import zipfile
from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape as xml_escape

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_cell(value: Any) -> str:
    """Prevent CSV/Excel formula injection while formatting scalar values cleanly."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in FORMULA_PREFIXES:
        return f"'{text}"
    return text


def render_csv_bytes(
    *,
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[Any]],
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([sanitize_cell(title)])
    writer.writerow([sanitize_cell(subtitle)])
    writer.writerow([])
    writer.writerow([sanitize_cell(h) for h in headers])
    for row in rows:
        writer.writerow([sanitize_cell(col) for col in row])
    return buf.getvalue().encode("utf-8")


def _col_letter(idx: int) -> str:
    res = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def render_xlsx_bytes(
    *,
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[Any]],
) -> bytes:
    """Build a compliant OOXML (.xlsx) workbook in memory using zipfile + XML."""
    sheet_rows: list[list[Any]] = [
        [sanitize_cell(title)],
        [sanitize_cell(subtitle)],
        [],
        [sanitize_cell(h) for h in headers],
    ]
    for r in rows:
        sheet_rows.append([sanitize_cell(c) if not isinstance(c, (int, float)) else c for c in r])

    shared_strings: list[str] = []
    shared_index: dict[str, int] = {}

    def _intern(s: str) -> int:
        if s not in shared_index:
            shared_index[s] = len(shared_strings)
            shared_strings.append(s)
        return shared_index[s]

    row_xml_parts: list[str] = []
    for r_idx, r_vals in enumerate(sheet_rows, start=1):
        cells_xml: list[str] = []
        for c_idx, val in enumerate(r_vals):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells_xml.append(f'<c r="{ref}" s="0"><v>{val}</v></c>')
            else:
                s_idx = _intern(str(val))
                style_id = "1" if r_idx in (1, 4) else "0"
                cells_xml.append(f'<c r="{ref}" t="s" s="{style_id}"><v>{s_idx}</v></c>')
        row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells_xml)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(row_xml_parts)}</sheetData>"
        "</worksheet>"
    )

    sst_items = "".join(f"<si><t>{xml_escape(s)}</t></si>" for s in shared_strings)
    shared_strings_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        f'count="{len(shared_strings)}" uniqueCount="{len(shared_strings)}">'
        f"{sst_items}</sst>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        "</cellXfs>"
        "</styleSheet>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
        "</Types>"
    )

    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="BI Report" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
        "</Relationships>"
    )

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/sharedStrings.xml", shared_strings_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return out.getvalue()


def _pdf_escape(text: str) -> str:
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_pdf_bytes(
    *,
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[Any]],
) -> bytes:
    """Build a multi-page PDF 1.4 document with Helvetica typography and valid xref table."""
    lines: list[str] = [
        f"SocionAI - SocionAI Enterprise Analytics | {title}",
        subtitle,
        f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "-" * 92,
        " | ".join(str(h)[:22] for h in headers),
        "-" * 92,
    ]
    for row in rows:
        lines.append(" | ".join(sanitize_cell(col)[:22] for col in row))

    lines_per_page = 46
    pages: list[list[str]] = [
        lines[i : i + lines_per_page] for i in range(0, len(lines), lines_per_page)
    ] or [[title]]

    objects: list[bytes] = []
    # 1: Catalog, 2: Pages placeholder, 3: Font Helvetica
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(b"")  # placeholder for 2 0 obj (Pages)
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    page_obj_ids: list[int] = []
    next_id = 4
    for page_lines in pages:
        content_ops = ["BT", "/F1 9 Tf", "40 760 Td", "14 TL"]
        for idx, line_txt in enumerate(page_lines):
            escaped = _pdf_escape(line_txt[:110])
            if idx == 0:
                content_ops.append(f"({escaped}) Tj")
            else:
                content_ops.append(f"T* ({escaped}) Tj")
        content_ops.append("ET")
        stream_bytes = "\n".join(content_ops).encode("latin-1", "replace")
        content_id = next_id
        page_id = next_id + 1
        next_id += 2

        objects.append(
            f"{content_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        objects.append(
            (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\n"
                f"endobj\n"
            ).encode("ascii")
        )
        page_obj_ids.append(page_id)

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects[1] = (
        f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_ids)} >>\nendobj\n"
    ).encode("ascii")

    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    pdf.extend(
        (f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n").encode(
            "ascii"
        )
    )
    return bytes(pdf)


def generate_report_export(
    *,
    export_format: str,
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[Any]],
) -> tuple[bytes, str, str, str]:
    """
    Generate PDF/XLSX/CSV export bytes and return:
    (content_bytes, mime_type, file_extension, sha256_hex)
    """
    fmt = export_format.strip().upper()
    if fmt == "CSV":
        content = render_csv_bytes(title=title, subtitle=subtitle, headers=headers, rows=rows)
        mime = "text/csv; charset=utf-8"
        ext = "csv"
    elif fmt == "XLSX":
        content = render_xlsx_bytes(title=title, subtitle=subtitle, headers=headers, rows=rows)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    elif fmt == "PDF":
        content = render_pdf_bytes(title=title, subtitle=subtitle, headers=headers, rows=rows)
        mime = "application/pdf"
        ext = "pdf"
    else:
        raise ValueError(f"Unsupported export format '{export_format}'. Supported: PDF, XLSX, CSV.")

    checksum = hashlib.sha256(content).hexdigest()
    return content, mime, ext, checksum
