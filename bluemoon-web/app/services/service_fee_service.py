"""V2: phí gửi xe và thu hộ điện, nước, internet.

Mỗi khoản là một hóa đơn thường, nên thu tiền, đối soát, chốt sổ và báo cáo dùng lại nguyên phần V1.
Cột invoices.area giữ số lượng: số xe với phí gửi xe, 1 với khoản thu hộ.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_TREASURER
from app.core.formatting import dec_str, format_date_vn, format_month_vn, format_vnd, to_decimal, validate_billing_month
from app.core.security import ConflictError, ValidationError, require_role
from app.dao import billing_dao
from app.dao.base_dao import execute_insert, fetch_all, fetch_one
from app.db.database import db_session, transaction
from app.services.billing_service import _ensure_period_not_closed
from app.services.notification_service import publish_event_notification
from app.services.system_service import log_action

DUE_DAY = 25
MAX_VEHICLES = 20
MAX_AMOUNT = Decimal("100000000.00")
# Mã dịch vụ: (loại khoản thu, tên, đơn giá đ/xe/tháng theo đề bài). Thu hộ nhập thẳng số tiền nên không có đơn giá.
SERVICES: dict[str, tuple[str, str, Decimal | None]] = {
    "XE_MAY": ("GUI_XE", "Phí gửi xe máy", Decimal("70000.00")),
    "O_TO": ("GUI_XE", "Phí gửi ô tô", Decimal("1200000.00")),
    "DIEN": ("THU_HO", "Thu hộ tiền điện", None),
    "NUOC": ("THU_HO", "Thu hộ tiền nước", None),
    "INTERNET": ("THU_HO", "Thu hộ internet", None),
}


def _get_service(code: Any) -> tuple[str, str, Decimal | None]:
    if not isinstance(code, str) or code not in SERVICES:
        raise ValidationError("Vui lòng chọn dịch vụ hợp lệ.", field="service")
    return SERVICES[code]


def _find_fee_id(conn: Any, code: str) -> int | None:
    ftype, name, _ = SERVICES[code]
    fee = fetch_one(conn, "SELECT id FROM fee_categories WHERE type = ? AND name = ? ORDER BY id LIMIT 1", (ftype, name))
    return int(fee["id"]) if fee else None


def _read_rows(conn: Any, code: str, month: str) -> list[dict[str, Any]]:
    """Mỗi hộ đang hoạt động một dòng. Số xe gợi ý lấy từ hóa đơn gần nhất trước kỳ đang chọn."""
    rows = fetch_all(
        conn,
        """
        SELECT h.id AS household_id, h.household_code, a.apartment_number, r.full_name AS head_name
        FROM households h
        JOIN apartments a ON a.id = h.apartment_id
        LEFT JOIN residents r ON r.id = h.head_resident_id
        WHERE h.status = 'ACTIVE'
        ORDER BY a.floor ASC, a.apartment_number ASC
        """,
    )
    invoices: dict[int, list[dict[str, Any]]] = {}
    fee_id = _find_fee_id(conn, code)
    if fee_id is not None:
        for inv in fetch_all(
            conn,
            """
            SELECT household_id, billing_month, area, amount, paid_amount FROM invoices
            WHERE fee_category_id = ? AND billing_month <= ? ORDER BY billing_month ASC
            """,
            (fee_id, month),
        ):
            invoices.setdefault(int(inv["household_id"]), []).append(inv)

    is_parking = SERVICES[code][2] is not None
    for row in rows:
        history = invoices.get(int(row["household_id"]), [])
        previous = [inv for inv in history if inv["billing_month"] < month]
        current = next((inv for inv in history if inv["billing_month"] == month), None)
        debt = sum((to_decimal(inv["amount"]) - to_decimal(inv["paid_amount"]) for inv in previous), Decimal("0.00"))
        row["previous_debt"] = dec_str(debt)
        row["issued_amount"] = dec_str(current["amount"]) if current else None
        row["issued_quantity"] = int(to_decimal(current["area"])) if current and is_parking else None
        row["suggested_quantity"] = int(to_decimal(previous[-1]["area"])) if previous and is_parking else None
    return rows


def get_service_sheet(actor: dict[str, Any] | None, code: Any, billing_month: str | None) -> dict[str, Any]:
    require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    _, name, unit_price = _get_service(code)
    month = validate_billing_month(billing_month)
    with db_session() as conn:
        rows = _read_rows(conn, code, month)
        is_closed = billing_dao.find_debt_closing_by_month(conn, month) is not None
    return {
        "service": code,
        "name": name,
        "unit_price": dec_str(unit_price) if unit_price is not None else None,
        "billing_month": month,
        "is_closed_period": is_closed,
        "items": rows,
    }


def _parse_values(raw_items: Any, is_parking: bool) -> dict[int, Decimal]:
    """Bỏ qua hộ để trống hoặc nhập 0."""
    values: dict[int, Decimal] = {}
    if not isinstance(raw_items, list):
        raise ValidationError("Danh sách hộ không hợp lệ.", field="items")
    for item in raw_items:
        try:
            household_id = int(str(item["household_id"]))
            raw_value = item.get("value")
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise ValidationError("Danh sách hộ không hợp lệ.", field="items") from exc
        value = to_decimal(raw_value, field="value", allow_none=True)
        if value == 0:
            continue
        if is_parking and (value < 0 or value > MAX_VEHICLES or value != value.to_integral_value()):
            raise ValidationError(f"Số xe phải là số nguyên từ 0 đến {MAX_VEHICLES}.", field="value")
        if not is_parking and (value < 0 or value > MAX_AMOUNT):
            raise ValidationError(f"Số tiền thu hộ phải từ 0 đến {format_vnd(MAX_AMOUNT)} đ.", field="value")
        values[household_id] = value
    if not values:
        raise ValidationError(f"Chưa nhập {'số xe' if is_parking else 'số tiền'} cho hộ nào.", field="value")
    return values


def issue_service_fees(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    issuer = require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    code = data.get("service")
    ftype, name, unit_price = _get_service(code)
    month = validate_billing_month(data.get("billing_month"))
    values = _parse_values(data.get("items"), unit_price is not None)
    due_date = date(int(month[:4]), int(month[5:7]), DUE_DAY).isoformat()

    issued, total = 0, Decimal("0.00")
    with transaction() as conn:
        _ensure_period_not_closed(conn, month)
        households = {int(row["household_id"]): row for row in _read_rows(conn, code, month)}
        if not values.keys() <= households.keys():
            raise ValidationError("Có hộ không tồn tại hoặc không còn hoạt động.", field="items")

        fee_id = _find_fee_id(conn, code)
        if fee_id is None:
            # Danh mục được tạo khi dùng lần đầu, không cần thêm vào dữ liệu mẫu.
            fee_id = execute_insert(
                conn,
                """
                INSERT INTO fee_categories (name, type, unit_price, start_date, end_date, due_day, status)
                VALUES (?, ?, ?, ?, NULL, ?, 'ACTIVE')
                """,
                (name, ftype, dec_str(unit_price), f"{month}-01", DUE_DAY),
            )

        for household_id, value in values.items():
            household = households[household_id]
            if household["issued_amount"] is not None:
                continue
            quantity, price = (Decimal("1.00"), value) if unit_price is None else (value, unit_price)
            amount = quantity * price
            invoice_id = billing_dao.insert_invoice(
                conn,
                household_id=household_id,
                fee_category_id=fee_id,
                billing_month=month,
                area=dec_str(quantity),
                unit_price=dec_str(price),
                amount=dec_str(amount),
                previous_debt=household["previous_debt"],
                due_date=due_date,
            )
            detail = "" if unit_price is None else f" ({int(quantity)} xe × {format_vnd(price)} đ/xe)"
            publish_event_notification(
                conn,
                f"Thông báo phí kỳ {format_month_vn(month)} - {name}",
                f"Hộ {household['household_code']} (Căn {household['apartment_number']}): "
                f"{name} kỳ này {format_vnd(amount)} đ{detail}, "
                f"nợ kỳ trước {format_vnd(household['previous_debt'])} đ. Hạn nộp: {format_date_vn(due_date)}.",
                "PHAT_HANH_PHI",
                f"HOUSEHOLD:{household_id}",
                related_entity_id=invoice_id,
                publisher_id=issuer["id"],
            )
            issued += 1
            total += amount

        if not issued:
            raise ConflictError(f"Các hộ đã nhập đều có hóa đơn {name} kỳ {format_month_vn(month)}.")
        log_action(
            conn,
            issuer["id"],
            "ISSUE_SERVICE_FEE",
            f"month:{month},fee:{fee_id}",
            f"COUNT:{issued},TOTAL:{dec_str(total)}",
            is_alert=False,
        )
    return {
        "billing_month": month,
        "issued_count": issued,
        "skipped_existing": len(values) - issued,
        "total_current": dec_str(total),
        "message": f"Đã phát hành {issued} hóa đơn {name} kỳ {format_month_vn(month)}, tổng {format_vnd(total)} đ.",
    }
