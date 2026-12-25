"""Tiện ích chuẩn hóa dữ liệu, tiền tệ DECIMAL, ngày tháng và ẩn thông tin nhạy cảm (Nghị định 13/2023/NĐ-CP)."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from app.core.security import ValidationError

QUANT_2 = Decimal("0.01")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^(0|\+84)[0-9]{8,11}$")
CCCD_RE = re.compile(r"^[0-9]{12}$")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def to_decimal(val: Any, field: str | None = None, allow_none: bool = False) -> Decimal:
    """Chuyển đổi an toàn sang Decimal(0.01) - tuyệt đối không dùng float (NFR-03)."""
    if val is None or (isinstance(val, str) and not val.strip()):
        if allow_none:
            return Decimal("0.00")
        raise ValidationError("Giá trị số không được để trống.", field=field)
    if isinstance(val, Decimal):
        return val.quantize(QUANT_2, rounding=ROUND_HALF_UP)
    if isinstance(val, float):
        # Chuyển qua str để tránh sai số nhị phân nếu lỡ nhận float từ JSON
        val = str(val)
    try:
        cleaned = str(val).strip().replace(" ", "")
        # Hỗ trợ chuỗi số thuần hoặc có dấu phẩy thập phân kiểu Việt nếu không có dấu chấm
        if "," in cleaned and "." not in cleaned:
            cleaned = cleaned.replace(",", ".")
        number = Decimal(cleaned).quantize(QUANT_2, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError("Định dạng số không hợp lệ.", field=field) from exc
    if not number.is_finite():
        raise ValidationError("Định dạng số không hợp lệ.", field=field)
    return number


def dec_str(val: Any) -> str:
    """Biểu diễn chuẩn 2 chữ số thập phân để lưu CSDL và trả API."""
    return f"{to_decimal(val, allow_none=True):.2f}"


def format_vnd(val: Any) -> str:
    """Định dạng tiền VNĐ với dấu chấm phân tách hàng nghìn (ví dụ: 598.500)."""
    amount = to_decimal(val, allow_none=True)
    rounded = amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return f"{int(rounded):,}".replace(",", ".")


def format_area(val: Any) -> str:
    """Định dạng diện tích m²."""
    area = to_decimal(val, allow_none=True)
    s = f"{area:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def parse_date(val: Any, field: str | None = None, required: bool = True) -> date | None:
    """Phân tích ngày từ ISO (YYYY-MM-DD) hoặc dd/mm/yyyy."""
    if val is None or (isinstance(val, str) and not val.strip()):
        if required:
            raise ValidationError("Ngày không được để trống.", field=field)
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValidationError("Định dạng ngày không hợp lệ (hỗ trợ YYYY-MM-DD hoặc dd/mm/yyyy).", field=field)


def format_date_vn(val: Any) -> str:
    if not val:
        return ""
    if isinstance(val, str):
        s = val.strip()[:10]
        try:
            d = datetime.strptime(s, "%Y-%m-%d").date()
            return d.strftime("%d/%m/%Y")
        except ValueError:
            return val
    if isinstance(val, (date, datetime)):
        return val.strftime("%d/%m/%Y")
    return str(val)


def format_month_vn(val: Any) -> str:
    """Định dạng kỳ thu từ YYYY-MM sang mm/yyyy (SRS §3.21.2, FR-C08)."""
    if not val:
        return ""
    s = str(val).strip()
    if len(s) >= 7 and s[4] == "-":
        return f"{s[5:7]}/{s[0:4]}"
    return s


def format_datetime_vn(val: Any) -> str:
    if not val:
        return ""
    if isinstance(val, str):
        s = val.strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s)
            return dt.strftime("%d/%m/%Y %H:%M")
        except ValueError:
            return val
    if isinstance(val, datetime):
        return val.strftime("%d/%m/%Y %H:%M")
    return str(val)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def local_now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def calculate_age_on(dob: date, ref_date: date) -> int:
    """Tính tuổi chính xác đến ngày tham chiếu (UC016 - danh sách cử tri >= 18 tuổi)."""
    years = ref_date.year - dob.year
    if (ref_date.month, ref_date.day) < (dob.month, dob.day):
        years -= 1
    return years


def mask_cccd(cccd: str | None) -> str:
    if not cccd:
        return ""
    s = cccd.strip()
    if len(s) <= 4:
        return "*" * len(s)
    return ("*" * (len(s) - 4)) + s[-4:]


def mask_phone(phone: str | None) -> str:
    if not phone:
        return ""
    s = phone.strip()
    if len(s) <= 4:
        return "*" * len(s)
    return ("*" * (len(s) - 4)) + s[-4:]


def validate_email(email: str | None, field: str = "email") -> str | None:
    if email is None or not email.strip():
        return None
    cleaned = email.strip()
    if not EMAIL_RE.match(cleaned):
        raise ValidationError("Định dạng email không hợp lệ (ví dụ: ten@bluemoon.vn).", field=field)
    return cleaned


def validate_phone(phone: str | None, field: str = "phone") -> str | None:
    if phone is None or not phone.strip():
        return None
    cleaned = re.sub(r"[\s.-]", "", phone.strip())
    if not PHONE_RE.match(cleaned):
        raise ValidationError("Số điện thoại không hợp lệ (bắt đầu bằng 0 hoặc +84, gồm 9–12 chữ số).", field=field)
    return cleaned


def validate_cccd(cccd: str | None, required: bool = False, field: str = "id_number") -> str | None:
    if cccd is None or not cccd.strip():
        if required:
            raise ValidationError("Công dân từ 14 tuổi trở lên bắt buộc nhập số CCCD (12 chữ số).", field=field)
        return None
    cleaned = cccd.strip()
    if not CCCD_RE.match(cleaned):
        raise ValidationError("Số CCCD phải gồm đúng 12 chữ số.", field=field)
    return cleaned


def validate_billing_month(month_str: str | None, field: str = "billing_month") -> str:
    if not month_str or not MONTH_RE.match(month_str.strip()):
        raise ValidationError("Kỳ thu phí phải đúng định dạng YYYY-MM (ví dụ: 2026-11).", field=field)
    return month_str.strip()
