"""Tầng Service xử lý Dashboard, Thống kê Tài chính & Báo cáo Hành chính cho Chính quyền (UC016)."""

from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_RESIDENT, ROLE_TREASURER
from app.core.crypto import decrypt_field
from app.core.formatting import (
    calculate_age_on,
    dec_str,
    format_date_vn,
    format_month_vn,
    format_vnd,
    mask_cccd,
    mask_phone,
    parse_date,
    to_decimal,
    validate_billing_month,
)
from app.core.security import ForbiddenError, ValidationError, require_active_user, require_role
from app.dao import notification_dao
from app.db.database import db_session, transaction
from app.services.system_service import log_action_safe

UNVERIFIED_EXPENSE_NOTE = "Chưa có dữ liệu chi được xác minh từ BQT hoặc thủ quỹ."


def get_dashboard_summary(actor: dict[str, Any] | None) -> dict[str, Any]:
    user = require_active_user(actor)
    with db_session() as conn:
        if user["role"] == ROLE_RESIDENT:
            hh_id = user.get("household_id")
            if not hh_id:
                raise ForbiddenError("Tài khoản chưa gắn hộ gia đình.")
            hh = conn.execute(
                """
                SELECT h.*, a.apartment_number, a.floor, a.area
                FROM households h JOIN apartments a ON a.id = h.apartment_id
                WHERE h.id = ?
                """,
                (hh_id,),
            ).fetchone()
            member_count = conn.execute(
                "SELECT COUNT(*) FROM residents WHERE household_id = ? AND status NOT IN ('CHUYEN_DI', 'INACTIVE')",
                (hh_id,),
            ).fetchone()[0]
            inv_rows = conn.execute(
                "SELECT amount, paid_amount, billing_month, status FROM invoices WHERE household_id = ?",
                (hh_id,),
            ).fetchall()
            total_debt = sum(
                ((to_decimal(r["amount"]) - to_decimal(r["paid_amount"])).max(Decimal("0.00")) for r in inv_rows),
                Decimal("0.00"),
            )
            total_paid = sum(
                (
                    to_decimal(r["amount"])
                    for r in conn.execute(
                        "SELECT amount FROM payments WHERE household_id = ? AND status = 'CONFIRMED'", (hh_id,)
                    ).fetchall()
                ),
                Decimal("0.00"),
            )
            pending_transfers = conn.execute(
                "SELECT COUNT(*) FROM payments WHERE household_id = ? AND status = 'PENDING_RECONCILIATION'",
                (hh_id,),
            ).fetchone()[0]
            open_tickets = conn.execute(
                "SELECT COUNT(*) FROM tickets WHERE household_id = ? AND status IN ('PENDING', 'NEED_INFO')",
                (hh_id,),
            ).fetchone()[0]
            today_iso = date.today().isoformat()
            recent_notis = conn.execute(
                f"""
                SELECT n.id, n.title, n.type, n.created_at FROM notifications n
                WHERE n.status = 'PUBLISHED' AND n.target_group IN ('ALL', ?, ?, ?)
                  AND {notification_dao.effective_on_condition(conn, "n")}
                ORDER BY n.id DESC LIMIT 5
                """,
                (ROLE_RESIDENT, f"HOUSEHOLD:{hh_id}", f"USER:{user['id']}", today_iso, today_iso),
            ).fetchall()
            # Xu hướng nộp phí 6 tháng gần nhất của hộ
            trend_rows = conn.execute(
                """
                SELECT billing_month, amount, paid_amount
                FROM invoices
                WHERE household_id = ?
                ORDER BY billing_month ASC
                """,
                (hh_id,),
            ).fetchall()
            by_month: dict[str, dict[str, Decimal]] = {}
            for r in trend_rows:
                m = r["billing_month"]
                slot = by_month.setdefault(m, {"receivable": Decimal("0.00"), "collected": Decimal("0.00")})
                slot["receivable"] += to_decimal(r["amount"])
                slot["collected"] += to_decimal(r["paid_amount"])
            months_sorted = sorted(by_month.keys())[-6:]
            monthly_trend = [
                {
                    "month": m,
                    "receivable": dec_str(by_month[m]["receivable"]),
                    "collected": dec_str(by_month[m]["collected"]),
                    "remaining": dec_str((by_month[m]["receivable"] - by_month[m]["collected"]).max(Decimal("0.00"))),
                }
                for m in months_sorted
            ]
            return {
                "role": user["role"],
                "household": dict(hh) if hh else None,
                "kpis": {
                    "member_count": int(member_count),
                    "total_debt": dec_str(total_debt),
                    "total_paid": dec_str(total_paid),
                    "pending_transfers": int(pending_transfers),
                    "open_tickets": int(open_tickets),
                },
                "monthly_trend": monthly_trend,
                "recent_notifications": [dict(n) for n in recent_notis],
            }

        # Dashboard cho Ban Quản trị & Thủ quỹ / Kế toán
        apt_total = conn.execute("SELECT COUNT(*) FROM apartments WHERE status != 'INACTIVE'").fetchone()[0]
        apt_occupied = conn.execute("SELECT COUNT(*) FROM apartments WHERE status = 'OCCUPIED'").fetchone()[0]
        hh_active = conn.execute("SELECT COUNT(*) FROM households WHERE status = 'ACTIVE'").fetchone()[0]
        res_rows = conn.execute(
            "SELECT status, date_of_birth FROM residents WHERE status NOT IN ('CHUYEN_DI', 'INACTIVE')"
        ).fetchall()
        res_active = len(res_rows)

        latest_month_row = conn.execute("SELECT MAX(billing_month) AS m FROM invoices").fetchone()
        latest_month = latest_month_row["m"] if latest_month_row and latest_month_row["m"] else date.today().strftime("%Y-%m")

        inv_all = conn.execute("SELECT billing_month, amount, paid_amount, status FROM invoices").fetchall()
        by_month: dict[str, dict[str, Decimal]] = {}
        latest_status_counts = {"PAID": 0, "PARTIAL": 0, "UNPAID": 0}
        for r in inv_all:
            m = r["billing_month"]
            slot = by_month.setdefault(m, {"receivable": Decimal("0.00"), "collected": Decimal("0.00")})
            slot["receivable"] += to_decimal(r["amount"])
            slot["collected"] += to_decimal(r["paid_amount"])
            if m == latest_month:
                st = r["status"] if r["status"] in latest_status_counts else "UNPAID"
                latest_status_counts[st] += 1

        cur_slot = by_month.get(latest_month, {"receivable": Decimal("0.00"), "collected": Decimal("0.00")})
        cur_rem = (cur_slot["receivable"] - cur_slot["collected"]).max(Decimal("0.00"))
        rate = (
            (cur_slot["collected"] * Decimal("100") / cur_slot["receivable"]).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            if cur_slot["receivable"] > Decimal("0.00")
            else Decimal("0.0")
        )

        months_sorted = sorted(by_month.keys())[-6:]
        monthly_trend = [
            {
                "month": m,
                "receivable": dec_str(by_month[m]["receivable"]),
                "collected": dec_str(by_month[m]["collected"]),
                "remaining": dec_str((by_month[m]["receivable"] - by_month[m]["collected"]).max(Decimal("0.00"))),
            }
            for m in months_sorted
        ]

        # Tổng hợp quỹ tự nguyện bằng Decimal.
        vol_payments = conn.execute(
            """
            SELECT fc.id, fc.name, p.amount
            FROM fee_categories fc
            LEFT JOIN payments p ON p.fee_category_id = fc.id AND p.status = 'CONFIRMED'
            WHERE fc.type = 'TU_NGUYEN'
            ORDER BY fc.id
            """
        ).fetchall()
        fund_map: dict[str, Decimal] = {}
        for vp in vol_payments:
            fund_map.setdefault(vp["name"], Decimal("0.00"))
            if vp["amount"] is not None:
                fund_map[vp["name"]] += to_decimal(vp["amount"])
        voluntary_total = sum(fund_map.values(), Decimal("0.00"))
        voluntary_by_fund = [{"name": k, "amount": dec_str(v)} for k, v in fund_map.items()]

        # Cơ cấu nhân khẩu theo độ tuổi & trạng thái cư trú
        today = date.today()
        demographics = {"THUONG_TRU": 0, "TAM_TRU": 0, "TAM_VANG": 0, "CHILDREN_U18": 0, "ADULT_18_59": 0, "SENIOR_60P": 0}
        for r in res_rows:
            st = r["status"]
            if st in demographics:
                demographics[st] += 1
            if r["date_of_birth"]:
                dob = parse_date(r["date_of_birth"], required=False)
                if dob:
                    age = calculate_age_on(dob, today)
                    if age < 18:
                        demographics["CHILDREN_U18"] += 1
                    elif age < 60:
                        demographics["ADULT_18_59"] += 1
                    else:
                        demographics["SENIOR_60P"] += 1

        pending_tickets = conn.execute("SELECT COUNT(*) FROM tickets WHERE status IN ('PENDING', 'NEED_INFO')").fetchone()[0]
        pending_recon = conn.execute("SELECT COUNT(*) FROM payments WHERE status = 'PENDING_RECONCILIATION'").fetchone()[0]
        pending_accounts = conn.execute("SELECT COUNT(*) FROM users WHERE status = 'PENDING'").fetchone()[0]
        alert_logs = conn.execute("SELECT COUNT(*) FROM audit_logs WHERE is_alert = 1").fetchone()[0]

        recent_payments = conn.execute(
            """
            SELECT p.id, p.receipt_code, p.amount, p.method, p.paid_at, p.status,
                   h.household_code, a.apartment_number, fc.name AS fee_name
            FROM payments p
            JOIN households h ON h.id = p.household_id
            JOIN apartments a ON a.id = h.apartment_id
            JOIN fee_categories fc ON fc.id = p.fee_category_id
            ORDER BY p.id DESC LIMIT 6
            """
        ).fetchall()

    return {
        "role": user["role"],
        "latest_month": latest_month,
        "kpis": {
            "apartments_total": int(apt_total),
            "apartments_occupied": int(apt_occupied),
            "households_active": int(hh_active),
            "residents_active": int(res_active),
            "month_receivable": dec_str(cur_slot["receivable"]),
            "month_collected": dec_str(cur_slot["collected"]),
            "month_remaining": dec_str(cur_rem),
            "collection_rate_pct": float(rate),
            "voluntary_total": dec_str(voluntary_total),
            "pending_tickets": int(pending_tickets),
            "pending_reconciliation": int(pending_recon),
            "pending_accounts": int(pending_accounts),
            "security_alerts": int(alert_logs),
        },
        "charts": {
            "monthly_trend": monthly_trend,
            "invoice_status": latest_status_counts,
            "voluntary_by_fund": voluntary_by_fund,
            "demographics": demographics,
        },
        "recent_payments": [dict(p) for p in recent_payments],
    }


def generate_financial_report(
    actor: dict[str, Any] | None,
    billing_month: str | None = None,
    from_month: str | None = None,
    to_month: str | None = None,
) -> dict[str, Any]:
    require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    if from_month or to_month:
        fm = validate_billing_month(from_month, field="from_month") if from_month else "2000-01"
        tm = validate_billing_month(to_month, field="to_month") if to_month else date.today().strftime("%Y-%m")
        if fm > tm:
            raise ValidationError("Từ kỳ không được sau Đến kỳ.", field="to_month")
        period_label = f"{format_month_vn(fm)} – {format_month_vn(tm)}"
        inv_where = "i.billing_month >= ? AND i.billing_month <= ?"
        inv_params: tuple[Any, ...] = (fm, tm)
        month_str = f"{fm}_to_{tm}"
    else:
        month_str = validate_billing_month(billing_month) if billing_month else date.today().strftime("%Y-%m")
        fm = month_str
        tm = month_str
        period_label = format_month_vn(month_str)
        inv_where = "i.billing_month = ?"
        inv_params = (month_str,)

    vol_where = (
        "fc.type = 'TU_NGUYEN' AND p.status = 'CONFIRMED' "
        "AND substr(p.paid_at, 1, 7) >= ? AND substr(p.paid_at, 1, 7) <= ?"
    )
    vol_params = (fm, tm)

    with transaction(read_only=True) as conn:
        inv_rows = conn.execute(
            f"""
            SELECT i.*, h.household_code, a.apartment_number, r.full_name AS head_name, fc.name AS fee_name
            FROM invoices i
            JOIN households h ON h.id = i.household_id
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            JOIN fee_categories fc ON fc.id = i.fee_category_id
            WHERE {inv_where}
            ORDER BY i.billing_month DESC, a.apartment_number ASC, fc.id ASC
            """,
            inv_params,
        ).fetchall()

        vol_cats = conn.execute(
            "SELECT id, name FROM fee_categories WHERE type = 'TU_NGUYEN' ORDER BY id ASC"
        ).fetchall()
        vol_pays = conn.execute(
            f"""
            SELECT p.*, fc.name AS fund_name
            FROM payments p
            JOIN fee_categories fc ON fc.id = p.fee_category_id
            WHERE {vol_where}
            """,
            vol_params,
        ).fetchall()
        closing_rows = conn.execute(
            """
            SELECT billing_month, total_receivable, total_collected, total_remaining, closed_at
            FROM debt_closings
            WHERE billing_month BETWEEN ? AND ?
            ORDER BY billing_month
            """,
            (fm, tm),
        ).fetchall()

    mandatory_receivable = Decimal("0.00")
    mandatory_collected = Decimal("0.00")
    by_category: dict[str, dict[str, Any]] = {}
    debtor_rows: list[dict[str, Any]] = []

    for r in inv_rows:
        amt = to_decimal(r["amount"])
        paid = to_decimal(r["paid_amount"])
        rem = (amt - paid).max(Decimal("0.00"))
        mandatory_receivable += amt
        mandatory_collected += paid

        cat = by_category.setdefault(
            r["fee_name"],
            {"fee_name": r["fee_name"], "receivable": Decimal("0.00"), "collected": Decimal("0.00"), "remaining": Decimal("0.00"), "paid_count": 0, "unpaid_count": 0},
        )
        cat["receivable"] += amt
        cat["collected"] += paid
        cat["remaining"] += rem
        if rem == Decimal("0.00"):
            cat["paid_count"] += 1
        else:
            cat["unpaid_count"] += 1
            debtor_rows.append(
                {
                    "billing_month": r["billing_month"],
                    "household_code": r["household_code"],
                    "apartment_number": r["apartment_number"],
                    "head_name": r["head_name"] or "",
                    "fee_name": r["fee_name"],
                    "amount": dec_str(amt),
                    "paid_amount": dec_str(paid),
                    "remaining_amount": dec_str(rem),
                    "due_date": r["due_date"],
                }
            )

    mandatory_remaining = (mandatory_receivable - mandatory_collected).max(Decimal("0.00"))
    category_summary = [
        {
            "fee_name": v["fee_name"],
            "receivable": dec_str(v["receivable"]),
            "collected": dec_str(v["collected"]),
            "remaining": dec_str(v["remaining"]),
            "paid_count": v["paid_count"],
            "unpaid_count": v["unpaid_count"],
        }
        for v in by_category.values()
    ]

    fund_summary_map: dict[int, dict[str, Any]] = {
        int(vc["id"]): {"id": int(vc["id"]), "fund_name": vc["name"], "collected": Decimal("0.00"), "donor_count": 0}
        for vc in vol_cats
    }
    voluntary_total = Decimal("0.00")
    for p in vol_pays:
        fid = int(p["fee_category_id"])
        amt = to_decimal(p["amount"])
        voluntary_total += amt
        if fid in fund_summary_map:
            fund_summary_map[fid]["collected"] += amt
            fund_summary_map[fid]["donor_count"] += 1

    voluntary_summary = [
        {
            "id": v["id"],
            "fund_name": v["fund_name"],
            "collected": dec_str(v["collected"]),
            "donor_count": v["donor_count"],
            "verified_expense": None,  # UC016 2b: không tự suy diễn chi = 0 khi thiếu nguồn chi
        }
        for v in fund_summary_map.values()
    ]

    return {
        "billing_month": month_str,
        "from_month": fm,
        "to_month": tm,
        "period_label": period_label,
        "current_balance_label": "Công nợ hiện hành",
        "closing_snapshot_label": "Số liệu tại lúc chốt",
        "closed_snapshots": [
            {
                "billing_month": row["billing_month"],
                "closed_at": row["closed_at"],
                "total_receivable": dec_str(to_decimal(row["total_receivable"])),
                "total_collected": dec_str(to_decimal(row["total_collected"])),
                "total_remaining": dec_str(to_decimal(row["total_remaining"])),
            }
            for row in closing_rows
        ],
        "mandatory_receivable": dec_str(mandatory_receivable),
        "mandatory_collected": dec_str(mandatory_collected),
        "mandatory_remaining": dec_str(mandatory_remaining),
        "voluntary_total": dec_str(voluntary_total),
        "category_summary": category_summary,
        "debtors": debtor_rows,
        "voluntary_summary": voluntary_summary,
        "expense_note": UNVERIFIED_EXPENSE_NOTE,
    }


def generate_admin_report(
    actor: dict[str, Any] | None,
    report_type: str | None,
    reference_date_str: str | None = None,
    min_age: int | None = None,
    max_age: int | None = None,
    from_date_str: str | None = None,
    to_date_str: str | None = None,
    fee_category_id: int | None = None,
) -> dict[str, Any]:
    if not actor or actor.get("role") != ROLE_ADMIN:
        if actor:
            log_action_safe(actor.get("id"), "ACCESS_DENIED", f"admin_report:{report_type}", f"ROLE:{actor.get('role')}", is_alert=True)
        require_role(actor, ROLE_ADMIN)

    rtype = (report_type or "").strip().upper()
    ref_date = parse_date(reference_date_str, field="reference_date", required=False) or date.today()
    rows: list[dict[str, Any]] = []

    with db_session() as conn:
        if rtype == "CU_TRI":
            res = conn.execute(
                """
                SELECT r.*, h.household_code, a.apartment_number
                FROM residents r
                JOIN households h ON h.id = r.household_id
                JOIN apartments a ON a.id = h.apartment_id
                WHERE r.status IN ('THUONG_TRU', 'TAM_TRU')
                ORDER BY a.apartment_number ASC, r.full_name ASC
                """
            ).fetchall()
            for r in res:
                if not r["date_of_birth"]:
                    # UC016 luồng 3a: Thiếu ngày sinh -> đánh dấu Cần xác minh thay vì bỏ qua
                    rows.append(
                        {
                            "resident_id": r["id"],
                            "full_name": r["full_name"],
                            "apartment_number": r["apartment_number"],
                            "household_code": r["household_code"],
                            "date_of_birth": "",
                            "age": None,
                            "gender": r["gender"],
                            "status": r["status"],
                            "needs_verification": True,
                            "note": "CẦN XÁC MINH: Thiếu ngày sinh để xác định điều kiện tuổi cử tri",
                        }
                    )
                    continue
                dob = parse_date(r["date_of_birth"], required=False)
                if not dob:
                    continue
                age = calculate_age_on(dob, ref_date)
                if age >= 18:
                    rows.append(
                        {
                            "resident_id": r["id"],
                            "full_name": r["full_name"],
                            "apartment_number": r["apartment_number"],
                            "household_code": r["household_code"],
                            "date_of_birth": r["date_of_birth"],
                            "age": age,
                            "gender": r["gender"],
                            "status": r["status"],
                            "needs_verification": False,
                            "note": f"Đủ {age} tuổi tính đến {format_date_vn(ref_date)} (cần đối chiếu điều kiện pháp lý cử tri nếu có)",
                        }
                    )

        elif rtype == "SU_KIEN_TIEM_PHONG":
            lo = 0 if min_age is None else int(min_age)
            hi = 120 if max_age is None else int(max_age)
            if lo > hi:
                raise ValidationError("Tuổi tối thiểu không được lớn hơn tuổi tối đa.", field="min_age")
            res = conn.execute(
                """
                SELECT r.*, h.household_code, a.apartment_number
                FROM residents r
                JOIN households h ON h.id = r.household_id
                JOIN apartments a ON a.id = h.apartment_id
                WHERE r.status NOT IN ('CHUYEN_DI', 'INACTIVE')
                ORDER BY a.apartment_number ASC, r.full_name ASC
                """
            ).fetchall()
            for r in res:
                if not r["date_of_birth"]:
                    rows.append(
                        {
                            "resident_id": r["id"],
                            "full_name": r["full_name"],
                            "apartment_number": r["apartment_number"],
                            "household_code": r["household_code"],
                            "date_of_birth": "",
                            "age": None,
                            "gender": r["gender"],
                            "status": r["status"],
                            "note": "CẦN XÁC MINH: Thiếu ngày sinh",
                        }
                    )
                    continue
                dob = parse_date(r["date_of_birth"], required=False)
                if not dob:
                    continue
                age = calculate_age_on(dob, ref_date)
                if lo <= age <= hi:
                    rows.append(
                        {
                            "resident_id": r["id"],
                            "full_name": r["full_name"],
                            "apartment_number": r["apartment_number"],
                            "household_code": r["household_code"],
                            "date_of_birth": r["date_of_birth"],
                            "age": age,
                            "gender": r["gender"],
                            "status": r["status"],
                            "note": f"Độ tuổi {age} (phù hợp tiêu chí {lo}–{hi} tuổi)",
                        }
                    )

        elif rtype == "TAM_TRU_TAM_VANG":
            fdate = parse_date(from_date_str, field="from_date", required=False)
            tdate = parse_date(to_date_str, field="to_date", required=False)
            if fdate and tdate and fdate > tdate:
                raise ValidationError("Từ ngày không được sau Đến ngày.", field="to_date")
            recs = conn.execute(
                """
                SELECT rr.*, r.full_name, r.date_of_birth, r.gender, h.household_code, a.apartment_number
                FROM residence_records rr
                JOIN residents r ON r.id = rr.resident_id
                JOIN households h ON h.id = r.household_id
                JOIN apartments a ON a.id = h.apartment_id
                WHERE rr.type IN ('TAM_TRU', 'TAM_VANG')
                ORDER BY rr.from_date DESC, rr.id DESC
                """
            ).fetchall()
            for rec in recs:
                rf = parse_date(rec["from_date"], required=False)
                rt = parse_date(rec["to_date"], required=False)
                if fdate and rt and rt < fdate:
                    continue
                if tdate and rf and rf > tdate:
                    continue
                rows.append(
                    {
                        "resident_id": rec["resident_id"],
                        "full_name": rec["full_name"],
                        "apartment_number": rec["apartment_number"],
                        "household_code": rec["household_code"],
                        "date_of_birth": rec["date_of_birth"] or "",
                        "gender": rec["gender"] or "",
                        "status": rec["type"],
                        "note": f"Từ {format_date_vn(rec['from_date'])}"
                        + (f" đến {format_date_vn(rec['to_date'])}" if rec["to_date"] else "")
                        + (f" — {rec['reason']}" if rec["reason"] else ""),
                    }
                )

        elif rtype == "QUY_TU_THIEN":
            where = ["fc.type = 'TU_NGUYEN'", "p.status = 'CONFIRMED'"]
            params: list[Any] = []
            if fee_category_id:
                where.append("fc.id = ?")
                params.append(int(fee_category_id))
            pays = conn.execute(
                f"""
                SELECT p.receipt_code, p.amount, p.method, p.paid_at,
                       h.household_code, h.phone, a.apartment_number,
                       r.full_name AS head_name, r.id_number, fc.name AS fund_name
                FROM payments p
                JOIN fee_categories fc ON fc.id = p.fee_category_id
                JOIN households h ON h.id = p.household_id
                JOIN apartments a ON a.id = h.apartment_id
                LEFT JOIN residents r ON r.id = h.head_resident_id
                WHERE {' AND '.join(where)}
                ORDER BY p.paid_at DESC
                """,
                params,
            ).fetchall()
            for p in pays:
                # Nghị định 13/2023/NĐ-CP: Giải mã rồi ẩn CCCD & SĐT trên báo cáo công khai
                rows.append(
                    {
                        "receipt_code": p["receipt_code"],
                        "fund_name": p["fund_name"],
                        "household_code": p["household_code"],
                        "apartment_number": p["apartment_number"],
                        "head_name": p["head_name"] or "Chủ hộ",
                        "masked_id": mask_cccd(decrypt_field(p["id_number"])),
                        "masked_phone": mask_phone(decrypt_field(p["phone"])),
                        "amount": dec_str(p["amount"]),
                        "method": p["method"],
                        "paid_at": p["paid_at"],
                    }
                )
        else:
            raise ValidationError("Loại báo cáo hành chính không hợp lệ.", field="report_type")

    report = {
        "report_type": rtype,
        "reference_date": ref_date.isoformat(),
        "count": len(rows),
        "items": rows,
        "privacy_note": "Đã áp dụng giới hạn hiển thị dữ liệu cá nhân nhạy cảm (ẩn CCCD/SĐT) theo Nghị định 13/2023/NĐ-CP.",
    }
    if rtype == "QUY_TU_THIEN":
        report.update(
            collected_total=dec_str(sum((to_decimal(item["amount"]) for item in rows), Decimal("0.00"))),
            verified_expense=None,
            expense_note=UNVERIFIED_EXPENSE_NOTE,
        )
    return report


def export_report_csv(
    actor: dict[str, Any] | None,
    report_kind: str,
    billing_month: str | None = None,
    from_month: str | None = None,
    to_month: str | None = None,
    report_type: str | None = None,
    reference_date_str: str | None = None,
    min_age: int | None = None,
    max_age: int | None = None,
    from_date_str: str | None = None,
    to_date_str: str | None = None,
    fee_category_id: int | None = None,
) -> tuple[str, bytes]:
    user = require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    buf = io.StringIO()
    writer = csv.writer(buf)

    if report_kind == "FINANCIAL":
        rep = generate_financial_report(user, billing_month=billing_month, from_month=from_month, to_month=to_month)
        filename = f"bao_cao_tai_chinh_{rep['billing_month']}.csv"
        writer.writerow(["I. TỔNG HỢP PHÍ BẮT BUỘC THEO LOẠI", f"Kỳ: {rep['period_label']}", rep["current_balance_label"]])
        writer.writerow(["Loại khoản thu", "Phải thu (VND)", "Đã thu (VND)", "Còn nợ (VND)", "Số khoản đã đóng đủ", "Số khoản còn nợ"])
        for cat in rep["category_summary"]:
            writer.writerow([cat["fee_name"], cat["receivable"], cat["collected"], cat["remaining"], cat["paid_count"], cat["unpaid_count"]])
        writer.writerow(["TỔNG CỘNG PHÍ BẮT BUỘC", rep["mandatory_receivable"], rep["mandatory_collected"], rep["mandatory_remaining"], "", ""])
        writer.writerow([])
        if rep["closed_snapshots"]:
            writer.writerow([rep["closing_snapshot_label"]])
            writer.writerow(["Kỳ thu", "Phải thu (VND)", "Đã thu (VND)", "Còn nợ (VND)", "Thời điểm chốt"])
            for snapshot in rep["closed_snapshots"]:
                writer.writerow([
                    format_month_vn(snapshot["billing_month"]), snapshot["total_receivable"],
                    snapshot["total_collected"], snapshot["total_remaining"], snapshot["closed_at"],
                ])
            writer.writerow([])

        writer.writerow(["II. TỔNG HỢP QUỸ ĐÓNG GÓP TỰ NGUYỆN", rep["expense_note"]])
        writer.writerow(["Tên quỹ vận động", "Tổng thu (VND)", "Số lượt đóng góp", "Số chi xác minh"])
        for vf in rep["voluntary_summary"]:
            writer.writerow([vf["fund_name"], vf["collected"], vf["donor_count"], "Chưa có nguồn chi xác minh" if vf["verified_expense"] is None else vf["verified_expense"]])
        writer.writerow(["TỔNG THU QUỸ TỰ NGUYỆN", rep["voluntary_total"], "", ""])
        writer.writerow([])

        writer.writerow(["III. DANH SÁCH HỘ CÒN NỢ PHÍ BẮT BUỘC", rep["current_balance_label"]])
        writer.writerow(["Kỳ thu", "Mã hộ", "Căn hộ", "Chủ hộ", "Khoản thu", "Phải thu (VND)", "Đã nộp (VND)", "Còn nợ (VND)", "Hạn nộp"])
        for d in rep["debtors"]:
            writer.writerow([format_month_vn(d["billing_month"]), d["household_code"], d["apartment_number"], d["head_name"], d["fee_name"], d["amount"], d["paid_amount"], d["remaining_amount"], format_date_vn(d["due_date"])])
        if not rep["debtors"]:
            writer.writerow([rep["period_label"], "-", "-", "-", "100% các hộ đã hoàn thành nghĩa vụ phí bắt buộc", rep["mandatory_receivable"], rep["mandatory_collected"], "0.00", "-"])
        log_action_safe(user["id"], "REPORT_EXPORT", f"FINANCIAL:{rep['billing_month']}", f"ROWS:{len(rep['debtors'])}", is_alert=False)
    else:
        rep = generate_admin_report(
            user, report_type, reference_date_str, min_age, max_age, from_date_str, to_date_str, fee_category_id
        )
        filename = f"bao_cao_{(report_type or 'hanh_chinh').lower()}_{rep['reference_date']}.csv"
        if rep["report_type"] == "QUY_TU_THIEN":
            writer.writerow(["Mã biên lai", "Quỹ vận động", "Mã hộ", "Căn hộ", "Đại diện", "CCCD (ẩn)", "SĐT (ẩn)", "Số tiền (VND)", "Phương thức", "Thời điểm"])
            for it in rep["items"]:
                writer.writerow([it["receipt_code"], it["fund_name"], it["household_code"], it["apartment_number"], it["head_name"], it["masked_id"], it["masked_phone"], it["amount"], it["method"], it["paid_at"]])
            writer.writerow([])
            writer.writerow(["TỔNG THU ĐÃ XÁC NHẬN (VND)", rep["collected_total"]])
            writer.writerow(["Nguồn chi", rep["expense_note"]])
        else:
            writer.writerow(["Mã NK", "Họ và tên", "Căn hộ", "Mã hộ", "Ngày sinh", "Giới tính", "Trạng thái", "Ghi chú"])
            for it in rep["items"]:
                writer.writerow([it["resident_id"], it["full_name"], it["apartment_number"], it["household_code"], it["date_of_birth"], it["gender"], it["status"], it["note"]])
        log_action_safe(user["id"], "REPORT_EXPORT", f"ADMIN:{rep['report_type']}", f"ROWS:{rep['count']}", is_alert=False)

    return filename, ("\ufeff" + buf.getvalue()).encode("utf-8")
