"""Tầng Service xử lý Khoản thu, Lập kỳ tính phí tự động, Công nợ, Thanh toán & Chốt sổ (UC010 - UC015)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_RESIDENT, ROLE_TREASURER
from app.core.formatting import (
    dec_str,
    format_date_vn,
    format_month_vn,
    format_vnd,
    local_now_iso,
    parse_date,
    to_decimal,
    validate_billing_month,
)
from app.core.security import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
    require_active_user,
    require_role,
)
from app.dao import base_dao, billing_dao
from app.db.database import db_session, transaction
from app.services.notification_service import publish_event_notification
from app.services.system_service import log_action, log_action_safe

VALID_FEE_TYPES = {"BAT_BUOC_DIEN_TICH", "TU_NGUYEN"}
VALID_FEE_STATUSES = {"ACTIVE", "INACTIVE"}


def _enrich_invoice(row: Any) -> dict[str, Any]:
    d = dict(row)
    amount = to_decimal(d["amount"])
    paid = to_decimal(d["paid_amount"])
    prev_debt = to_decimal(d["previous_debt"])
    remaining = (amount - paid).max(Decimal("0.00"))
    total_payable = prev_debt + remaining
    today_iso = date.today().isoformat()
    is_overdue = remaining > Decimal("0.00") and str(d["due_date"]) < today_iso
    d["remaining_amount"] = dec_str(remaining)
    d["total_payable"] = dec_str(total_payable)
    d["is_overdue"] = is_overdue
    return d


# ============================================================================
# 1. DANH MỤC KHOẢN THU (UC010)
# ============================================================================

def _is_open_on(fee: Any, today_iso: str) -> bool:
    """Khoản thu đang hoạt động và ngày xét nằm trong thời gian hiệu lực."""
    end_date = fee["end_date"]
    return (
        fee["status"] == "ACTIVE"
        and str(fee["start_date"])[:10] <= today_iso
        and (not end_date or today_iso <= str(end_date)[:10])
    )


def _ensure_fund_open(fee: Any) -> None:
    """Quỹ tự nguyện chỉ nhận tiền trong thời gian của đợt vận động (UC010, UC013, UC014)."""
    if _is_open_on(fee, date.today().isoformat()):
        return
    period = f"từ {format_date_vn(fee['start_date'])}"
    if fee["end_date"]:
        period += f" đến {format_date_vn(fee['end_date'])}"
    raise ValidationError(f"Đợt đóng góp chỉ nhận tiền {period}.", field="fee_category_id")


def list_fee_categories(
    actor: dict[str, Any] | None,
    ftype: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    require_active_user(actor)
    where = ["1=1"]
    params: list[Any] = []
    if ftype and ftype.strip():
        where.append("fc.type = ?")
        params.append(ftype.strip().upper())
    if status and status.strip():
        where.append("fc.status = ?")
        params.append(status.strip().upper())
    where_sql = " AND ".join(where)
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT fc.*,
                   (SELECT COUNT(*) FROM invoices i WHERE i.fee_category_id = fc.id) AS invoice_count,
                   (SELECT COUNT(*) FROM payments p WHERE p.fee_category_id = fc.id AND p.status = 'CONFIRMED') AS payment_count
            FROM fee_categories fc
            WHERE {where_sql}
            ORDER BY CASE WHEN fc.type = 'BAT_BUOC_DIEN_TICH' THEN 0 ELSE 1 END, fc.id DESC
            """,
            params,
        ).fetchall()
    today_iso = date.today().isoformat()
    return [{**dict(r), "is_open": _is_open_on(r, today_iso)} for r in rows]


def _parse_fee_unit_price(value: Any) -> Decimal:
    unit_price = to_decimal(value, field="unit_price")
    if not unit_price.is_finite() or not Decimal("0.00") <= unit_price <= Decimal("9999999999999.99"):
        raise ValidationError("Đơn giá phải từ 0 đến 9.999.999.999.999,99.", field="unit_price")
    return unit_price


def create_fee_category(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    name = (data.get("name") or "").strip()
    ftype = (data.get("type") or "").strip().upper()
    if len(name) < 3 or len(name) > 150:
        raise ValidationError("Tên khoản thu phải từ 3 đến 150 ký tự.", field="name")
    if ftype not in VALID_FEE_TYPES:
        raise ValidationError("Loại khoản thu phải là Bắt buộc theo diện tích hoặc Tự nguyện.", field="type")

    start_date = parse_date(data.get("start_date"), field="start_date", required=True)
    end_date = parse_date(data.get("end_date"), field="end_date", required=False)
    assert start_date is not None
    if end_date and start_date > end_date:
        raise ValidationError("Ngày bắt đầu không được sau ngày kết thúc.", field="end_date")

    due_day = None
    if ftype == "BAT_BUOC_DIEN_TICH":
        unit_price = _parse_fee_unit_price(data.get("unit_price"))
        raw_due = data.get("due_day")
        if raw_due not in (None, ""):
            try:
                due_day = int(raw_due)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Ngày hạn nộp hàng tháng phải là số nguyên 1–31.", field="due_day") from exc
            if due_day < 1 or due_day > 31:
                raise ValidationError("Ngày hạn nộp hàng tháng phải từ 1 đến 31.", field="due_day")
        else:
            due_day = 25
    else:
        unit_price = Decimal("0.00")

    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO fee_categories (name, type, unit_price, start_date, end_date, due_day, status)
            VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE')
            """,
            (name, ftype, dec_str(unit_price), start_date.isoformat(), end_date.isoformat() if end_date else None, due_day),
        )
        fid = int(cur.lastrowid)
        if ftype == "BAT_BUOC_DIEN_TICH":
            billing_dao.insert_fee_price(
                conn, fid, dec_str(unit_price), start_date.isoformat(), end_date.isoformat() if end_date else None,
            )
        log_action(conn, admin["id"], "FEE_CATEGORY_CREATE", f"fee:{name}", f"{ftype}:{dec_str(unit_price)}", is_alert=False)
        row = conn.execute("SELECT * FROM fee_categories WHERE id = ?", (fid,)).fetchone()
    return dict(row)


def update_fee_category(actor: dict[str, Any] | None, fee_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        existing = billing_dao.find_fee_category_by_id(conn, fee_id, for_update=True)
        if not existing:
            raise NotFoundError(f"Không tìm thấy khoản thu #{fee_id}.")

        name = (data.get("name") if data.get("name") is not None else existing["name"]).strip()
        if len(name) < 3 or len(name) > 150:
            raise ValidationError("Tên khoản thu phải từ 3 đến 150 ký tự.", field="name")
        ftype = (data.get("type") or existing["type"]).strip().upper()
        if ftype not in VALID_FEE_TYPES:
            raise ValidationError("Loại khoản thu không hợp lệ.", field="type")

        raw_price = data.get("unit_price") if data.get("unit_price") is not None else existing["unit_price"]
        unit_price = _parse_fee_unit_price(raw_price) if ftype == "BAT_BUOC_DIEN_TICH" else Decimal("0.00")

        raw_start = data.get("start_date") if data.get("start_date") is not None else existing["start_date"]
        start_date = parse_date(raw_start, field="start_date", required=True)
        end_date = parse_date(data.get("end_date", existing["end_date"]), field="end_date", required=False)
        assert start_date is not None
        if end_date and start_date > end_date:
            raise ValidationError("Ngày bắt đầu không được sau ngày kết thúc.", field="end_date")
        start_iso = start_date.isoformat()
        end_iso = end_date.isoformat() if end_date else None

        prices = billing_dao.list_fee_prices(conn, fee_id)
        has_invoices = conn.execute(
            "SELECT 1 FROM invoices WHERE fee_category_id = ? LIMIT 1", (fee_id,),
        ).fetchone() is not None
        # Có thể sửa mốc giá ban đầu khi khoản thu chưa có hiệu lực và chưa có hóa đơn.
        price_has_started = bool(prices and prices[0]["start_date"] <= date.today().isoformat())
        if has_invoices or len(prices) > 1 or price_has_started:
            if ftype != existing["type"] or unit_price != to_decimal(existing["unit_price"]):
                raise ConflictError("Khoản thu đã có lịch sử giá hoặc hóa đơn. Hãy lên lịch mức giá mới.")
            if prices and start_iso != existing["start_date"]:
                raise ConflictError("Không thể đổi ngày bắt đầu của khoản thu đã có lịch sử giá hoặc hóa đơn.")
        if len(prices) > 1 and end_iso is not None and end_iso < prices[-1]["start_date"]:
            raise ConflictError("Ngày kết thúc khoản thu không được trước mức giá đã lên lịch.")

        due_day = existing["due_day"]
        if "due_day" in data:
            raw_due = data["due_day"]
            try:
                due_day = int(raw_due) if raw_due not in (None, "") else None
            except (TypeError, ValueError) as exc:
                raise ValidationError("Ngày hạn nộp hàng tháng phải là số nguyên 1–31.", field="due_day") from exc
            if due_day is not None and (due_day < 1 or due_day > 31):
                raise ValidationError("Ngày hạn nộp phải từ 1 đến 31.", field="due_day")

        status = (data.get("status") or existing["status"]).strip().upper()
        if status not in VALID_FEE_STATUSES:
            raise ValidationError("Trạng thái khoản thu không hợp lệ.", field="status")

        conn.execute(
            """
            UPDATE fee_categories
            SET name = ?, type = ?, unit_price = ?, start_date = ?, end_date = ?, due_day = ?, status = ?
            WHERE id = ?
            """,
            (name, ftype, dec_str(unit_price), start_iso, end_iso, due_day, status, fee_id),
        )
        if ftype == "BAT_BUOC_DIEN_TICH":
            if not prices:
                billing_dao.insert_fee_price(conn, fee_id, dec_str(unit_price), start_iso, end_iso)
            elif len(prices) == 1:
                conn.execute(
                    """
                    UPDATE fee_category_prices SET unit_price = ?, start_date = ?, end_date = ?
                    WHERE fee_category_id = ? AND start_date = ?
                    """,
                    (dec_str(unit_price), start_iso, end_iso, fee_id, prices[0]["start_date"]),
                )
            elif end_iso != existing["end_date"]:
                billing_dao.update_fee_price_end(conn, fee_id, prices[-1]["start_date"], end_iso)
        elif prices:
            conn.execute("DELETE FROM fee_category_prices WHERE fee_category_id = ?", (fee_id,))

        log_action(conn, admin["id"], "FEE_CATEGORY_UPDATE", f"fee:{fee_id}", status, is_alert=False)
        updated = billing_dao.find_fee_category_by_id(conn, fee_id)
        assert updated is not None
        return updated


def list_fee_prices(actor: dict[str, Any] | None, fee_id: int) -> list[dict[str, Any]]:
    require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    with db_session() as conn:
        if not billing_dao.find_fee_category_by_id(conn, fee_id):
            raise NotFoundError(f"Không tìm thấy khoản thu #{fee_id}.")
        return billing_dao.list_fee_prices(conn, fee_id)


def schedule_fee_price(actor: dict[str, Any] | None, fee_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    unit_price = dec_str(_parse_fee_unit_price(data.get("unit_price")))
    start_date = parse_date(data.get("start_date"), field="start_date", required=True)
    assert start_date is not None
    start_iso = start_date.isoformat()

    with transaction() as conn:
        fee = billing_dao.find_fee_category_by_id(conn, fee_id, for_update=True)
        if not fee:
            raise NotFoundError(f"Không tìm thấy khoản thu #{fee_id}.")
        if fee["type"] != "BAT_BUOC_DIEN_TICH":
            raise ValidationError("Chỉ lên lịch đơn giá cho khoản phí bắt buộc theo diện tích.")
        if start_date <= date.today():
            raise ValidationError("Ngày áp dụng giá mới phải sau ngày hiện tại.", field="start_date")
        prices = billing_dao.list_fee_prices(conn, fee_id)
        previous = prices[-1]
        if start_iso <= previous["start_date"]:
            raise ConflictError("Mốc giá mới phải sau mốc giá cuối cùng đã lưu.")
        end_iso = fee["end_date"]
        if end_iso is not None and start_iso > end_iso:
            raise ValidationError("Mốc giá nằm sau ngày kết thúc khoản thu.", field="start_date")

        # Kỳ chưa lập dùng giá tại ngày đầu khoản thu có hiệu lực trong tháng.
        # Giá đổi giữa tháng chỉ ảnh hưởng từ kỳ tháng kế tiếp.
        month_operator = ">=" if start_date.day == 1 else ">"
        has_affected_invoice = conn.execute(
            f"SELECT 1 FROM invoices WHERE fee_category_id = ? AND billing_month {month_operator} ? LIMIT 1",
            (fee_id, start_iso[:7]),
        ).fetchone()
        if has_affected_invoice:
            raise ConflictError("Mức giá mới ảnh hưởng đến kỳ đã phát hành hóa đơn.")

        previous_end = (start_date - timedelta(days=1)).isoformat()
        billing_dao.update_fee_price_end(conn, fee_id, previous["start_date"], previous_end)
        billing_dao.insert_fee_price(conn, fee_id, unit_price, start_iso, end_iso)
        log_action(conn, admin["id"], "FEE_PRICE_SCHEDULE", f"fee:{fee_id}", f"{start_iso}:{unit_price}", is_alert=False)

    return {"fee_category_id": fee_id, "unit_price": unit_price, "start_date": start_iso, "end_date": end_iso}


def deactivate_fee_category(actor: dict[str, Any] | None, fee_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM fee_categories WHERE id = ?", (fee_id,)).fetchone()
        if not existing:
            raise NotFoundError(f"Không tìm thấy khoản thu #{fee_id}.")
    with transaction() as conn:
        conn.execute("UPDATE fee_categories SET status = 'INACTIVE' WHERE id = ?", (fee_id,))
        log_action(conn, admin["id"], "FEE_CATEGORY_DISABLE", f"fee:{fee_id}", "INACTIVE", is_alert=False)
        row = conn.execute("SELECT * FROM fee_categories WHERE id = ?", (fee_id,)).fetchone()
    return dict(row)


# ============================================================================
# 2. LẬP KỲ, TÍNH PHÍ TỰ ĐỘNG & PHÁT HÀNH KHOẢN PHẢI THU (UC011)
# ============================================================================

def _last_day_of_month(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - date(year, month, 1)).days


def _ensure_period_not_closed(conn: Any, month_str: str) -> None:
    """Kỳ đã chốt không nhận thêm hóa đơn để số phải thu khớp với bản chốt (UC011, UC015)."""
    if billing_dao.find_debt_closing_by_month(conn, month_str):
        raise ConflictError(
            f"Kỳ {format_month_vn(month_str)} đã chốt sổ công nợ nên không thể phát hành thêm hóa đơn."
        )


def preview_monthly_billing(
    actor: dict[str, Any] | None,
    billing_month: str | None,
    fee_category_id: Any = "ALL",
) -> dict[str, Any]:
    require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    month_str = validate_billing_month(billing_month)
    year, month = int(month_str[:4]), int(month_str[5:7])
    max_day = _last_day_of_month(year, month)
    first_day = date(year, month, 1).isoformat()
    last_day = date(year, month, max_day).isoformat()
    fee_id = None
    if fee_category_id not in (None, "") and str(fee_category_id).upper() != "ALL":
        try:
            fee_id = int(str(fee_category_id))
        except ValueError as exc:
            raise ValidationError("Mã khoản thu không hợp lệ.", field="fee_category_id") from exc

    with db_session() as conn:
        _ensure_period_not_closed(conn, month_str)
        fees = billing_dao.list_billable_fee_prices(conn, first_day, last_day, fee_id)
        if not fees:
            if fee_id is not None:
                raise ValidationError(
                    "Khoản thu được chọn không có đơn giá phí bắt buộc hiệu lực trong kỳ này.",
                    field="fee_category_id",
                )
            raise ValidationError("Không có khoản phí bắt buộc nào có đơn giá hiệu lực trong kỳ này.")

        households = conn.execute(
            """
            SELECT h.id AS household_id, h.household_code, a.apartment_number, a.area,
                   r.full_name AS head_name
            FROM households h
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            WHERE h.status = 'ACTIVE'
            ORDER BY a.floor ASC, a.apartment_number ASC
            """
        ).fetchall()

        previews: list[dict[str, Any]] = []
        skipped_existing = 0
        total_current = Decimal("0.00")
        total_previous_debt = Decimal("0.00")

        for hh in households:
            area = to_decimal(hh["area"])
            if area <= Decimal("0.00"):
                raise ValidationError(f"Căn hộ của hộ {hh['household_code']} thiếu diện tích hợp lệ.")
            for fc in fees:
                exists = conn.execute(
                    "SELECT id FROM invoices WHERE household_id = ? AND fee_category_id = ? AND billing_month = ?",
                    (hh["household_id"], fc["id"], month_str),
                ).fetchone()
                if exists:
                    skipped_existing += 1
                    continue

                unit_price = to_decimal(fc["unit_price"])
                current_fee = (area * unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                # Nợ kỳ trước tách biệt rõ ràng từ các tháng < billing_month (UC011)
                prev_rows = conn.execute(
                    """
                    SELECT amount, paid_amount FROM invoices
                    WHERE household_id = ? AND fee_category_id = ? AND billing_month < ? AND status IN ('UNPAID', 'PARTIAL', 'CLOSED')
                    """,
                    (hh["household_id"], fc["id"], month_str),
                ).fetchall()
                prev_debt = Decimal("0.00")
                for pr in prev_rows:
                    diff = to_decimal(pr["amount"]) - to_decimal(pr["paid_amount"])
                    if diff > Decimal("0.00"):
                        prev_debt += diff

                due_day = min(int(fc["due_day"] or max_day), max_day)
                due_date = date(year, month, due_day).isoformat()

                total_current += current_fee
                total_previous_debt += prev_debt
                previews.append(
                    {
                        "household_id": hh["household_id"],
                        "household_code": hh["household_code"],
                        "apartment_number": hh["apartment_number"],
                        "head_name": hh["head_name"] or "",
                        "fee_category_id": fc["id"],
                        "fee_name": fc["name"],
                        "unit_price": dec_str(unit_price),
                        "billing_month": month_str,
                        "area": dec_str(area),
                        "amount": dec_str(current_fee),
                        "previous_debt": dec_str(prev_debt),
                        "total_payable": dec_str(current_fee + prev_debt),
                        "due_date": due_date,
                    }
                )

    return {
        "billing_month": month_str,
        "items": previews,
        "count": len(previews),
        "skipped_existing": skipped_existing,
        "total_current": dec_str(total_current),
        "total_previous_debt": dec_str(total_previous_debt),
        "total_combined": dec_str(total_current + total_previous_debt),
    }


def issue_monthly_billing(
    actor: dict[str, Any] | None,
    billing_month: str | None,
    fee_category_id: Any = "ALL",
) -> dict[str, Any]:
    issuer = require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    preview = preview_monthly_billing(issuer, billing_month, fee_category_id)
    items = preview["items"]
    if not items:
        raise ConflictError(
            f"Kỳ thu {preview['billing_month']} đã được phát hành đầy đủ cho các hộ hoạt động trước đó (không sinh trùng hóa đơn)."
        )

    with transaction() as conn:
        # Kiểm lại trong giao dịch ghi vì kỳ có thể vừa được chốt sau bước tính thử.
        _ensure_period_not_closed(conn, preview["billing_month"])
        for item in items:
            inv_id = billing_dao.insert_invoice(
                conn,
                household_id=item["household_id"],
                fee_category_id=item["fee_category_id"],
                billing_month=item["billing_month"],
                area=item["area"],
                unit_price=item["unit_price"],
                amount=item["amount"],
                previous_debt=item["previous_debt"],
                due_date=item["due_date"],
            )
            publish_event_notification(
                conn,
                f"Thông báo phí kỳ {format_month_vn(item['billing_month'])} - {item['fee_name']}",
                f"Hộ {item['household_code']} (Căn {item['apartment_number']}): "
                f"Phí kỳ này {format_vnd(item['amount'])} đ (diện tích {item['area']} m² × {format_vnd(item['unit_price'])} đ/m²), "
                f"nợ kỳ trước {format_vnd(item['previous_debt'])} đ. Hạn nộp: {format_date_vn(item['due_date'])}.",
                "PHAT_HANH_PHI",
                f"HOUSEHOLD:{item['household_id']}",
                related_entity_id=inv_id,
                publisher_id=issuer["id"],
            )
        log_action(
            conn,
            issuer["id"],
            "ISSUE_BILLING",
            f"month:{preview['billing_month']},fee:{fee_category_id}",
            f"COUNT:{len(items)},TOTAL:{preview['total_current']}",
            is_alert=False,
        )
    return {
        "billing_month": preview["billing_month"],
        "issued_count": len(items),
        "total_current": preview["total_current"],
        "total_previous_debt": preview["total_previous_debt"],
        "message": f"Đã phát hành thành công {len(items)} khoản phải thu cho kỳ {preview['billing_month']}.",
    }


# ============================================================================
# 3. TRA CỨU PHÍ, LỊCH SỬ THANH TOÁN & CÔNG NỢ (UC012)
# ============================================================================

def list_invoices(
    actor: dict[str, Any] | None,
    household_id: int | None = None,
    billing_month: str | None = None,
    from_month: str | None = None,
    to_month: str | None = None,
    fee_category_id: int | None = None,
    status: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    user = require_active_user(actor)
    if user["role"] == ROLE_RESIDENT:
        if not user.get("household_id"):
            raise ForbiddenError("Tài khoản chưa liên kết hộ gia đình.")
        if household_id and int(household_id) != int(user["household_id"]):
            log_action_safe(user["id"], "ACCESS_DENIED", f"invoices_hh:{household_id}", "CROSS_HOUSEHOLD", is_alert=True)
            raise ForbiddenError("Cư dân chỉ được tra cứu khoản phí của hộ gia đình mình.")
        household_id = int(user["household_id"])

    where = ["1=1"]
    params: list[Any] = []
    if household_id:
        where.append("i.household_id = ?")
        params.append(int(household_id))
    if billing_month and billing_month.strip():
        where.append("i.billing_month = ?")
        params.append(validate_billing_month(billing_month))
    else:
        if from_month and from_month.strip():
            fm = validate_billing_month(from_month, field="from_month")
            where.append("i.billing_month >= ?")
            params.append(fm)
        if to_month and to_month.strip():
            tm = validate_billing_month(to_month, field="to_month")
            where.append("i.billing_month <= ?")
            params.append(tm)
        if from_month and to_month and from_month.strip() > to_month.strip():
            raise ValidationError("Từ kỳ không được sau Đến kỳ.", field="to_month")
    if fee_category_id:
        where.append("i.fee_category_id = ?")
        params.append(int(fee_category_id))
    if status and status.strip():
        st = status.strip().upper()
        if st == "OUTSTANDING":
            where.append(
                "i.status IN ('UNPAID', 'PARTIAL', 'CLOSED') "
                "AND CAST(i.paid_amount AS DECIMAL(15, 2)) < CAST(i.amount AS DECIMAL(15, 2))"
            )
        else:
            where.append("i.status = ?")
            params.append(st)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(h.household_code LIKE ? OR a.apartment_number LIKE ? OR COALESCE(r.full_name, '') LIKE ? OR fc.name LIKE ?)")
        params.extend([kw, kw, kw, kw])

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM invoices i
            JOIN households h ON h.id = i.household_id
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            JOIN fee_categories fc ON fc.id = i.fee_category_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]

        all_matching = conn.execute(
            f"""
            SELECT i.amount, i.paid_amount
            FROM invoices i
            JOIN households h ON h.id = i.household_id
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            JOIN fee_categories fc ON fc.id = i.fee_category_id
            WHERE {where_sql}
            """,
            params,
        ).fetchall()

        sum_amount = sum((to_decimal(r["amount"]) for r in all_matching), Decimal("0.00"))
        sum_paid = sum((to_decimal(r["paid_amount"]) for r in all_matching), Decimal("0.00"))
        sum_remaining = (sum_amount - sum_paid).max(Decimal("0.00"))

        rows = conn.execute(
            f"""
            SELECT i.*, h.household_code, a.apartment_number, r.full_name AS head_name,
                   fc.name AS fee_name, fc.type AS fee_type,
                   COALESCE(NULLIF(i.unit_price, '0.00'), fc.unit_price) AS unit_price,
                   CASE WHEN dc.id IS NOT NULL THEN 1 ELSE 0 END AS is_closed_period
            FROM invoices i
            JOIN households h ON h.id = i.household_id
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            JOIN fee_categories fc ON fc.id = i.fee_category_id
            LEFT JOIN debt_closings dc ON dc.billing_month = i.billing_month
            WHERE {where_sql}
            ORDER BY i.billing_month DESC, a.apartment_number ASC, i.fee_category_id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "items": [_enrich_invoice(r) for r in rows],
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "summary": {
            "total_amount": dec_str(sum_amount),
            "total_paid": dec_str(sum_paid),
            "total_remaining": dec_str(sum_remaining),
        },
    }


def list_payments(
    actor: dict[str, Any] | None,
    household_id: int | None = None,
    status: str | None = None,
    method: str | None = None,
    ftype: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    user = require_active_user(actor)
    if user["role"] == ROLE_RESIDENT:
        if not user.get("household_id"):
            raise ForbiddenError("Tài khoản chưa liên kết hộ gia đình.")
        if household_id and int(household_id) != int(user["household_id"]):
            log_action_safe(user["id"], "ACCESS_DENIED", f"payments_hh:{household_id}", "CROSS_HOUSEHOLD", is_alert=True)
            raise ForbiddenError("Cư dân chỉ được xem lịch sử thanh toán của hộ mình.")
        household_id = int(user["household_id"])

    where = ["1=1"]
    params: list[Any] = []
    if household_id:
        where.append("p.household_id = ?")
        params.append(int(household_id))
    if status and status.strip():
        where.append("p.status = ?")
        params.append(status.strip().upper())
    if method and method.strip():
        where.append("p.method = ?")
        params.append(method.strip().upper())
    if ftype and ftype.strip():
        where.append("fc.type = ?")
        params.append(ftype.strip().upper())
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(p.receipt_code LIKE ? OR COALESCE(p.reference_code, '') LIKE ? OR h.household_code LIKE ? OR a.apartment_number LIKE ? OR fc.name LIKE ?)")
        params.extend([kw, kw, kw, kw, kw])

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM payments p
            JOIN households h ON h.id = p.household_id
            JOIN apartments a ON a.id = h.apartment_id
            JOIN fee_categories fc ON fc.id = p.fee_category_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        pending_recon = conn.execute("SELECT COUNT(*) FROM payments WHERE status = 'PENDING_RECONCILIATION'").fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT p.*, h.household_code, a.apartment_number, r.full_name AS head_name,
                   fc.name AS fee_name, fc.type AS fee_type,
                   inv.billing_month, cu.full_name AS collector_name
            FROM payments p
            JOIN households h ON h.id = p.household_id
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            JOIN fee_categories fc ON fc.id = p.fee_category_id
            LEFT JOIN invoices inv ON inv.id = p.invoice_id
            LEFT JOIN users cu ON cu.id = p.collector_id
            WHERE {where_sql}
            ORDER BY CASE WHEN p.status = 'PENDING_RECONCILIATION' THEN 0 ELSE 1 END, p.paid_at DESC, p.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "items": [dict(r) for r in rows],
        "total": int(total),
        "pending_reconciliation_count": int(pending_recon),
        "page": page,
        "page_size": page_size,
    }


def _get_payment_details(actor: dict[str, Any] | None, payment_id: int) -> dict[str, Any]:
    user = require_active_user(actor)
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT p.*, h.household_code, a.apartment_number, a.area,
                   r.full_name AS head_name, fc.name AS fee_name, fc.type AS fee_type,
                   inv.billing_month, inv.amount AS invoice_amount, inv.paid_amount AS invoice_paid_amount,
                   cu.full_name AS collector_name
            FROM payments p
            JOIN households h ON h.id = p.household_id
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            JOIN fee_categories fc ON fc.id = p.fee_category_id
            LEFT JOIN invoices inv ON inv.id = p.invoice_id
            LEFT JOIN users cu ON cu.id = p.collector_id
            WHERE p.id = ?
            """,
            (payment_id,),
        ).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy giao dịch #{payment_id}.")
    if user["role"] == ROLE_RESIDENT and int(row["household_id"]) != int(user.get("household_id") or -1):
        raise ForbiddenError("Cư dân chỉ được xem biên lai của hộ gia đình mình.")
    d = dict(row)
    if d.get("invoice_amount"):
        rem = (to_decimal(d["invoice_amount"]) - to_decimal(d["invoice_paid_amount"])).max(Decimal("0.00"))
        d["invoice_remaining"] = dec_str(rem)
    else:
        d["invoice_remaining"] = "0.00"
    return d


def get_payment_receipt(actor: dict[str, Any] | None, payment_id: int) -> dict[str, Any]:
    payment = _get_payment_details(actor, payment_id)
    if payment["status"] != "CONFIRMED":
        raise ConflictError("Chỉ giao dịch đã xác nhận mới có biên lai.")
    return payment


# ============================================================================
# 4. NỘP PHÍ CHUYỂN KHOẢN (UC013) & THU PHÍ / ĐỐI SOÁT (UC014)
# ============================================================================

def submit_bank_transfer(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    resident = require_role(actor, ROLE_RESIDENT)
    hh_id = resident.get("household_id")
    if not hh_id:
        raise ForbiddenError("Tài khoản chưa liên kết hộ gia đình.")

    amount = to_decimal(data.get("amount"), field="amount")
    if amount <= Decimal("0.00"):
        raise ValidationError("Số tiền chuyển khoản phải lớn hơn 0 đ.", field="amount")
    ref = (data.get("reference_code") or "").strip()
    if not ref:
        raise ValidationError("Vui lòng nhập mã tham chiếu giao dịch ngân hàng.", field="reference_code")

    raw_inv_id = data.get("invoice_id")
    invoice_id = int(raw_inv_id) if raw_inv_id not in (None, "") else None

    with db_session() as conn:
        if invoice_id is not None:
            inv = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
            if not inv or int(inv["household_id"]) != int(hh_id):
                raise ForbiddenError("Khoản phải thu không thuộc hộ gia đình của bạn.")
            billing_dao.ensure_reference_available(conn, ref)
            fee_category_id = int(inv["fee_category_id"])
            remaining = to_decimal(inv["amount"]) - to_decimal(inv["paid_amount"])
            if remaining <= Decimal("0.00"):
                raise ConflictError("Khoản phí này đã được thanh toán đủ.")
            if amount > remaining:
                raise ValidationError(
                    f"Số tiền chuyển khoản vượt quá dư nợ kỳ hiện tại ({format_vnd(remaining)} đ).",
                    field="amount",
                )
        else:
            try:
                fee_category_id = int(data.get("fee_category_id"))
            except (TypeError, ValueError) as exc:
                raise ValidationError("Vui lòng chọn đợt đóng góp tự nguyện.", field="fee_category_id") from exc
            fc = conn.execute("SELECT * FROM fee_categories WHERE id = ?", (fee_category_id,)).fetchone()
            if not fc or fc["status"] != "ACTIVE":
                raise ValidationError("Đợt đóng góp không tồn tại hoặc đã đóng.", field="fee_category_id")
            if fc["type"] != "TU_NGUYEN":
                raise ValidationError("Khoản thu bắt buộc phải thanh toán theo hóa đơn kỳ cụ thể.", field="invoice_id")
            _ensure_fund_open(fc)
            billing_dao.ensure_reference_available(conn, ref)

    receipt_code = f"CK-{uuid.uuid4().hex[:8].upper()}"
    with transaction() as conn:
        pid = billing_dao.insert_payment(
            conn, receipt_code=receipt_code, household_id=hh_id, invoice_id=invoice_id,
            fee_category_id=fee_category_id, amount=dec_str(amount), method="BANK_TRANSFER",
            reference_code=ref, paid_at=local_now_iso(), collector_id=None,
            status="PENDING_RECONCILIATION",
        )
        log_action(conn, resident["id"], "TRANSFER_SUBMIT", f"receipt:{receipt_code}", f"PENDING:{dec_str(amount)}", is_alert=False)
        publish_event_notification(
            conn,
            f"Giao dịch chuyển khoản chờ đối soát: {receipt_code}",
            f"Hộ {resident.get('household_code') or hh_id} đã khai báo chuyển khoản {format_vnd(amount)} đ (mã tham chiếu: {ref}).",
            "THONG_BAO",
            ROLE_TREASURER,
            related_entity_id=pid,
            publisher_id=resident["id"],
        )
    return _get_payment_details(resident, pid)


def record_payment(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    collector = require_role(actor, ROLE_TREASURER, ROLE_ADMIN)
    amount = to_decimal(data.get("amount"), field="amount")
    if not amount.is_finite() or amount <= Decimal("0.00"):
        raise ValidationError("Số tiền thực thu phải lớn hơn 0 đ.", field="amount")

    method = (data.get("method") or "CASH").strip().upper()
    if method not in ("CASH", "BANK_TRANSFER"):
        raise ValidationError("Phương thức thanh toán phải là CASH hoặc BANK_TRANSFER.", field="method")
    ref = (data.get("reference_code") or "").strip() or None
    if method == "BANK_TRANSFER" and not ref:
        raise ValidationError("Thanh toán chuyển khoản cần nhập mã tham chiếu giao dịch.", field="reference_code")

    try:
        hh_id = int(str(data.get("household_id")))
        fee_category_id = int(str(data.get("fee_category_id")))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Thiếu thông tin Hộ gia đình hoặc Khoản thu.") from exc

    raw_inv = data.get("invoice_id")
    try:
        invoice_id = int(str(raw_inv)) if raw_inv not in (None, "") else None
    except ValueError as exc:
        raise ValidationError("Mã hóa đơn phải là số nguyên hợp lệ.", field="invoice_id") from exc

    with transaction() as conn:
        hh = conn.execute("SELECT h.*, a.apartment_number FROM households h JOIN apartments a ON a.id = h.apartment_id WHERE h.id = ?", (hh_id,)).fetchone()
        if not hh:
            raise NotFoundError("Hộ gia đình không tồn tại.")
        fc = billing_dao.find_fee_category_by_id(conn, fee_category_id)
        if not fc or fc["status"] != "ACTIVE":
            raise ValidationError("Khoản thu hoặc đợt đóng góp chưa mở hoặc đã đóng.", field="fee_category_id")

        billing_dao.ensure_reference_available(conn, ref)

        if fc["type"] != "TU_NGUYEN":
            if invoice_id is None:
                raise ValidationError("Khoản phí bắt buộc phải gắn với hóa đơn cụ thể.", field="invoice_id")
            inv = billing_dao.find_invoice_by_id(conn, invoice_id, for_update=True)
            if not inv or int(inv["household_id"]) != hh_id:
                raise ValidationError("Không tìm thấy khoản phải thu hợp lệ của hộ này.", field="invoice_id")
            if int(inv["fee_category_id"]) != fee_category_id:
                raise ValidationError("Khoản thu được chọn không khớp với khoản thu trên hóa đơn.", field="fee_category_id")
            remaining = to_decimal(inv["amount"]) - to_decimal(inv["paid_amount"])
            if remaining <= Decimal("0.00"):
                raise ConflictError(
                    "Hóa đơn này đã được thanh toán đủ.",
                    details={"remaining_amount": "0.00"},
                )
            if amount > remaining:
                raise ValidationError(
                    f"Dư nợ hiện tại là {format_vnd(remaining)} đ. Vui lòng nhập số tiền phù hợp.",
                    field="amount",
                    details={"remaining_amount": dec_str(remaining)},
                )
            new_paid = to_decimal(inv["paid_amount"]) + amount
            new_status = "PAID" if new_paid >= to_decimal(inv["amount"]) else "PARTIAL"
            billing_dao.update_invoice_paid(conn, invoice_id, dec_str(new_paid), new_status)
        elif invoice_id is not None:
            raise ValidationError("Đóng góp quỹ tự nguyện phải được ghi riêng, không gắn với hóa đơn.", field="invoice_id")
        else:
            _ensure_fund_open(fc)

        receipt_code = f"BL-{uuid.uuid4().hex[:8].upper()}"
        paid_at = local_now_iso()
        pid = billing_dao.insert_payment(
            conn, receipt_code=receipt_code, household_id=hh_id, invoice_id=invoice_id,
            fee_category_id=fee_category_id, amount=dec_str(amount), method=method,
            reference_code=ref, paid_at=paid_at, collector_id=collector["id"],
            status="CONFIRMED",
        )
        log_action(
            conn,
            collector["id"],
            "PAYMENT_RECORD",
            f"receipt:{receipt_code}",
            f"{fc['name']}={dec_str(amount)}",
            is_alert=False,
        )
        publish_event_notification(
            conn,
            f"Xác nhận thanh toán {receipt_code}",
            f"Đã ghi nhận {format_vnd(amount)} đ cho {fc['name']} (Hộ {hh['household_code']}) vào lúc {paid_at}.",
            "XAC_NHAN_THANH_TOAN",
            f"HOUSEHOLD:{hh_id}",
            related_entity_id=pid,
            publisher_id=collector["id"],
        )
    return get_payment_receipt(collector, pid)


def reconcile_bank_transfer(
    actor: dict[str, Any] | None,
    payment_id: int,
    approve: bool,
    note: str | None = None,
) -> dict[str, Any]:
    collector = require_role(actor, ROLE_TREASURER, ROLE_ADMIN)
    with transaction() as conn:
        p = conn.execute("SELECT * FROM payments WHERE id = ?", (payment_id,)).fetchone()
        if not p:
            raise NotFoundError(f"Không tìm thấy giao dịch #{payment_id}.")
        reject_note = (note or "").strip()
        if not approve and not reject_note:
            raise ValidationError("Vui lòng nhập lý do từ chối đối soát giao dịch.", field="note")
        # Nhận quyền xử lý đúng một lần trước khi cập nhật hóa đơn hoặc ghi sự kiện.
        changed = conn.execute(
            """
            UPDATE payments SET status = ?, collector_id = ?
            WHERE id = ? AND status = 'PENDING_RECONCILIATION'
            """,
            ("CONFIRMED" if approve else "REJECTED", collector["id"], payment_id),
        )
        if changed.rowcount != 1:
            raise ConflictError("Giao dịch này không ở trạng thái chờ đối soát.")
        fc = conn.execute("SELECT * FROM fee_categories WHERE id = ?", (p["fee_category_id"],)).fetchone()
        amt = to_decimal(p["amount"])

        if approve:
            if p["invoice_id"] is not None:
                inv = billing_dao.find_invoice_by_id(conn, p["invoice_id"], for_update=True)
                if not inv:
                    raise NotFoundError("Không tìm thấy hóa đơn liên kết với giao dịch.")
                remaining = to_decimal(inv["amount"]) - to_decimal(inv["paid_amount"])
                if amt > remaining:
                    raise ConflictError(f"Số tiền chuyển khoản vượt quá dư nợ hiện tại ({format_vnd(remaining)} đ).")
                new_paid = to_decimal(inv["paid_amount"]) + amt
                new_status = "PAID" if new_paid >= to_decimal(inv["amount"]) else "PARTIAL"
                billing_dao.update_invoice_paid(conn, inv["id"], dec_str(new_paid), new_status)

            log_action(
                conn,
                collector["id"],
                "TRANSFER_APPROVE",
                f"receipt:{p['receipt_code']}",
                (note or "CONFIRMED").strip(),
                is_alert=False,
            )
            publish_event_notification(
                conn,
                f"Xác nhận chuyển khoản {p['receipt_code']}",
                f"Giao dịch chuyển khoản {format_vnd(amt)} đ ({fc['name']}) đã được Thủ quỹ đối soát và xác nhận thành công.",
                "XAC_NHAN_THANH_TOAN",
                f"HOUSEHOLD:{p['household_id']}",
                related_entity_id=payment_id,
                publisher_id=collector["id"],
            )
        else:
            log_action(
                conn,
                collector["id"],
                "TRANSFER_REJECT",
                f"receipt:{p['receipt_code']}",
                reject_note,
                is_alert=False,
            )
            publish_event_notification(
                conn,
                f"Từ chối đối soát chuyển khoản {p['receipt_code']}",
                f"Giao dịch chuyển khoản {format_vnd(amt)} đ (mã tham chiếu {p['reference_code']}) không được xác nhận. Lý do: {reject_note}",
                "THONG_BAO",
                f"HOUSEHOLD:{p['household_id']}",
                related_entity_id=payment_id,
                publisher_id=collector["id"],
            )
    return _get_payment_details(collector, payment_id)


# ============================================================================
# 5. CHỐT SỔ CÔNG NỢ & NHẮC NỢ (UC015)
# ============================================================================

def preview_debt_closing(actor: dict[str, Any] | None, billing_month: str | None) -> dict[str, Any]:
    require_role(actor, ROLE_TREASURER, ROLE_ADMIN)
    month_str = validate_billing_month(billing_month)
    with transaction(read_only=True) as conn:
        return _read_debt_closing(conn, month_str)


def _read_debt_closing(conn: Any, month_str: str) -> dict[str, Any]:
    already_closed = billing_dao.find_debt_closing_by_month(conn, month_str)
    rows = conn.execute(
        """
        SELECT i.*, h.household_code, a.apartment_number, r.full_name AS head_name, fc.name AS fee_name
        FROM invoices i
        JOIN households h ON h.id = i.household_id
        JOIN apartments a ON a.id = h.apartment_id
        LEFT JOIN residents r ON r.id = h.head_resident_id
        JOIN fee_categories fc ON fc.id = i.fee_category_id
        WHERE i.billing_month = ?
        ORDER BY a.apartment_number ASC, fc.id ASC
        """,
        (month_str,),
    ).fetchall()
    pending_recon_month = billing_dao.count_pending_reconciliation_for_month(conn, month_str)
    pending_recon_all = int(
        base_dao.fetch_scalar(conn, "SELECT COUNT(*) FROM payments WHERE status = 'PENDING_RECONCILIATION'", (), 0)
    )

    receivable = Decimal("0.00")
    collected = Decimal("0.00")
    unpaid_items: list[dict[str, Any]] = []
    for r in rows:
        amt = to_decimal(r["amount"])
        paid = to_decimal(r["paid_amount"])
        receivable += amt
        collected += paid
        rem = amt - paid
        if rem > Decimal("0.00"):
            item = _enrich_invoice(r)
            unpaid_items.append(item)

    remaining = (receivable - collected).max(Decimal("0.00"))
    return {
        "billing_month": month_str,
        "already_closed": bool(already_closed),
        "closed_snapshot": already_closed,
        "invoice_count": len(rows),
        "total_receivable": dec_str(receivable),
        "total_collected": dec_str(collected),
        "total_remaining": dec_str(remaining),
        "pending_reconciliation_count": int(pending_recon_month),
        "pending_reconciliation_total": int(pending_recon_all),
        "unpaid_count": len(unpaid_items),
        "unpaid_items": unpaid_items,
    }


def close_debt_period(
    actor: dict[str, Any] | None,
    billing_month: str | None,
    force_close: bool = False,
) -> dict[str, Any]:
    closer = require_role(actor, ROLE_TREASURER, ROLE_ADMIN)
    if not isinstance(force_close, bool):
        raise ValidationError("Xác nhận chốt khi còn giao dịch chờ phải là true hoặc false.", field="force_close")
    month_str = validate_billing_month(billing_month)
    with transaction(consistent_snapshot=True) as conn:
        closed_at = local_now_iso()
        preview = _read_debt_closing(conn, month_str)
        if preview["already_closed"]:
            raise ConflictError(f"Kỳ thu {format_month_vn(month_str)} đã được chốt sổ công nợ trước đó.")
        if preview["invoice_count"] == 0:
            raise ValidationError(f"Kỳ {format_month_vn(month_str)} chưa có khoản phải thu nào để chốt sổ.")
        if preview["pending_reconciliation_count"] > 0 and not force_close:
            raise ConflictError(
                f"Kỳ {format_month_vn(month_str)} còn {preview['pending_reconciliation_count']} giao dịch chuyển khoản chờ đối soát. "
                "Vui lòng đối soát xong hoặc xác nhận chốt sổ kèm bảo lưu giao dịch chờ."
            )
        billing_dao.insert_debt_closing(
            conn,
            billing_month=month_str,
            total_receivable=preview["total_receivable"],
            total_collected=preview["total_collected"],
            total_remaining=preview["total_remaining"],
            closed_by=int(closer["id"]),
            closed_at=closed_at,
        )
        closed_snapshot = billing_dao.find_debt_closing_by_month(conn, month_str)
        # Gửi thông báo nhắc nợ tới từng hộ còn dư nợ (UC015); hóa đơn giữ nguyên trạng thái UNPAID/PARTIAL/PAID
        # để vẫn cho phép thu bổ sung sau chốt mà bảo toàn số liệu lịch sử trong bảng debt_closings (UC015 4a).
        for inv in preview["unpaid_items"]:
            publish_event_notification(
                conn,
                f"Nhắc nợ phí kỳ {format_month_vn(month_str)} - {inv['fee_name']}",
                f"Hộ {inv['household_code']} (Căn {inv['apartment_number']}) còn dư nợ {format_vnd(inv['remaining_amount'])} đ "
                f"cho {inv['fee_name']} kỳ {format_month_vn(month_str)}. Vui lòng hoàn tất thanh toán.",
                "NHAC_NO",
                f"HOUSEHOLD:{inv['household_id']}",
                related_entity_id=inv["id"],
                publisher_id=closer["id"],
            )
        log_action(
            conn,
            closer["id"],
            "DEBT_CLOSE",
            f"month:{month_str}",
            f"RECEIVABLE={preview['total_receivable']},REMAINING={preview['total_remaining']},FORCE={int(force_close)}",
            is_alert=False,
        )

    msg = (
        f"100% các hộ đã hoàn thành nghĩa vụ nộp phí trong kỳ {format_month_vn(month_str)}."
        if preview["unpaid_count"] == 0
        else f"Đã chốt sổ kỳ {format_month_vn(month_str)} và gửi thông báo nhắc nợ tới {preview['unpaid_count']} khoản chưa hoàn thành."
    )
    return {**preview, "already_closed": True, "closed_snapshot": closed_snapshot, "message": msg}


def list_debt_closings(actor: dict[str, Any] | None) -> list[dict[str, Any]]:
    require_role(actor, ROLE_TREASURER, ROLE_ADMIN)
    with db_session() as conn:
        return billing_dao.list_debt_closings(conn)
