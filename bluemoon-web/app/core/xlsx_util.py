"""Đọc và tạo tệp Excel (.xlsx) chuẩn OOXML không phụ thuộc thư viện ngoài (UC007, RR#11)."""

from __future__ import annotations

import base64
import csv
import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, timedelta
from decimal import Decimal
from xml.sax.saxutils import escape

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
DATE_FORMAT_IDS = {14, 15, 16, 17, 22}


def _col_index(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha())
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return idx


def _col_letter(idx: int) -> str:
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(ord("A") + rem) + res
    return res


def _date_styles(zf: zipfile.ZipFile, ns: dict[str, str]) -> set[int]:
    if "xl/styles.xml" not in zf.namelist():
        return set()
    styles = ET.fromstring(zf.read("xl/styles.xml"))
    date_formats = set(DATE_FORMAT_IDS)
    for fmt in styles.findall("a:numFmts/a:numFmt", ns):
        code = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", fmt.attrib["formatCode"])
        if re.search(r"[dy]", code, re.IGNORECASE):
            date_formats.add(int(fmt.attrib["numFmtId"]))
    return {
        i for i, style in enumerate(styles.findall("a:cellXfs/a:xf", ns))
        if int(style.get("numFmtId", "0")) in date_formats
    }


def _excel_date(value: str, date_1904: bool) -> str:
    try:
        serial = Decimal(value)
        if not serial.is_finite() or not 0 <= serial <= 2958465:
            return value
        day = int(serial)
        if date_1904:
            return (date(1904, 1, 1) + timedelta(days=day)).isoformat()
        if day == 60:
            return "1900-02-29"  # Excel giữ ngày này vì tương thích. Bộ kiểm tra sẽ báo ngày không hợp lệ.
        return (date(1899, 12, 31) + timedelta(days=day - (day > 60))).isoformat()
    except (ArithmeticError, ValueError):
        return value


def xlsx_bytes_to_csv_text(raw_bytes: bytes) -> str:
    """Chuyển sheet đầu tiên của tệp .xlsx sang chuỗi CSV UTF-8 để tái sử dụng bộ kiểm tra chuẩn."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        names = set(zf.namelist())
        ns = {"a": NS_MAIN}
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("a:si", ns):
                shared_strings.append("".join(t.text or "" for t in si.findall(".//a:t", ns)))

        sheet_target = "xl/worksheets/sheet1.xml"
        date_1904 = False
        if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
            wb = ET.fromstring(zf.read("xl/workbook.xml"))
            props = wb.find("a:workbookPr", ns)
            date_1904 = props is not None and props.get("date1904") in {"1", "true"}
            rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            rmap = {rel.get("Id", ""): rel.get("Target", "") for rel in rels}
            first_sheet = wb.find(f".//{{{NS_MAIN}}}sheet")
            if first_sheet is not None:
                rid = first_sheet.attrib.get(f"{{{NS_REL}}}id", "")
                tgt = rmap.get(rid, "")
                if tgt:
                    tgt = tgt.lstrip("/") if tgt.startswith("/") else posixpath.normpath(posixpath.join("xl", tgt))
                    if tgt in names:
                        sheet_target = tgt

        if sheet_target not in names:
            raise ValueError("Tệp Excel (.xlsx) không có trang tính hợp lệ.")

        root = ET.fromstring(zf.read(sheet_target))
        date_styles = _date_styles(zf, ns)
        buf = io.StringIO()
        writer = csv.writer(buf)
        last_row = 0
        for row_el in root.findall(".//a:sheetData/a:row", ns):
            row_number = int(row_el.get("r", str(last_row + 1)))
            if not last_row < row_number <= 1048576:
                raise ValueError("Số dòng Excel không hợp lệ.")
            for _ in range(last_row + 1, row_number):
                writer.writerow([])
            last_row = row_number
            cell_map: dict[int, str] = {}
            row_max = 0
            for c in row_el.findall("a:c", ns):
                col = _col_index(c.attrib.get("r", ""))
                if col <= 0:
                    col = row_max + 1
                if col > 16384:
                    raise ValueError("Số cột Excel không hợp lệ.")
                ctype = c.attrib.get("t", "")
                v = c.find("a:v", ns)
                isel = c.find("a:is", ns)
                val = ""
                if ctype == "s" and v is not None and v.text:
                    idx = int(v.text)
                    val = shared_strings[idx] if 0 <= idx < len(shared_strings) else ""
                elif isel is not None:
                    val = "".join(t.text or "" for t in isel.findall(".//a:t", ns))
                elif v is not None and v.text is not None:
                    val = v.text
                    if ctype == "d":
                        val = val.split("T", 1)[0]
                    elif ctype in ("", "n"):
                        if int(c.get("s", "0")) in date_styles:
                            val = _excel_date(val, date_1904)
                        elif val.endswith(".0") and val[:-2].lstrip("-").isdigit():
                            val = val[:-2]
                val = val.strip()
                if val:
                    cell_map[col] = val
                    if col > row_max:
                        row_max = col
            writer.writerow([cell_map.get(i, "") for i in range(1, row_max + 1)])
        return buf.getvalue()


def xlsx_base64_to_csv_text(b64_str: str) -> str:
    cleaned = (b64_str or "").strip()
    if "," in cleaned and cleaned.startswith("data:"):
        cleaned = cleaned.split(",", 1)[1]
    raw = base64.b64decode("".join(cleaned.split()), validate=True)
    return xlsx_bytes_to_csv_text(raw)


def rows_to_xlsx_bytes(rows: list[list[str]], sheet_name: str = "MauNhap") -> bytes:
    """Tạo tệp .xlsx hợp lệ mở được bằng Microsoft Excel / LibreOffice / Google Sheets."""
    safe_sheet = escape(sheet_name[:31] or "Sheet1")
    sheet_rows_xml: list[str] = []
    for r_idx, row in enumerate(rows, start=1):
        cells_xml: list[str] = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            text = escape("" if val is None else str(val))
            cells_xml.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        sheet_rows_xml.append(f'<row r="{r_idx}">{"".join(cells_xml)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<worksheet xmlns="{NS_MAIN}">'
        f'<sheetData>{"".join(sheet_rows_xml)}</sheetData>'
        "</worksheet>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">'
        f'<sheets><sheet name="{safe_sheet}" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return out.getvalue()
