"""Khởi tạo dữ liệu mẫu thực tế cho Chung cư BlueMoon (30 tầng - Ngã tư Văn Phú)."""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal, ROUND_HALF_UP

from app.core.config import get_backup_dir, get_db_path
from app.core.crypto import blind_index, encrypt_field
from app.core.security import hash_password
from app.db.database import MySQLConnectionAdapter, backfill_fee_category_prices, transaction


def _dec(val: Decimal) -> str:
    return f"{val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"


def seed_database(conn: sqlite3.Connection | MySQLConnectionAdapter) -> None:
    pw_hash = hash_password("BlueMoon@2026")

    with transaction(conn):
        # 1. Căn hộ (18 căn hộ từ tầng 5 đến tầng 30, 15 căn có hộ ở, 3 căn trống)
        apartments = [
            ("0501", 5, "68.50", "OCCUPIED"),
            ("0602", 6, "75.00", "OCCUPIED"),
            ("0803", 8, "82.00", "OCCUPIED"),
            ("0904", 9, "90.00", "OCCUPIED"),
            ("1001", 10, "78.50", "OCCUPIED"),
            ("1102", 11, "88.00", "OCCUPIED"),
            ("1201", 12, "85.50", "OCCUPIED"),
            ("1202", 12, "72.00", "OCCUPIED"),
            ("1205", 12, "95.00", "OCCUPIED"),
            ("1501", 15, "102.00", "OCCUPIED"),
            ("1603", 16, "84.00", "OCCUPIED"),
            ("1802", 18, "92.50", "OCCUPIED"),
            ("2001", 20, "115.00", "OCCUPIED"),
            ("2404", 24, "98.00", "OCCUPIED"),
            ("3001", 30, "168.50", "OCCUPIED"),
            ("1505", 15, "110.00", "VACANT"),
            ("2103", 21, "86.00", "VACANT"),
            ("2802", 28, "120.00", "VACANT"),
        ]
        conn.executemany(
            "INSERT INTO apartments (apartment_number, floor, area, status) VALUES (?, ?, ?, ?)",
            apartments,
        )
        apt_rows = {
            r["apartment_number"]: r
            for r in conn.execute("SELECT id, apartment_number, area FROM apartments").fetchall()
        }

        # 2. Hộ gia đình (15 hộ)
        households = [
            ("H0501", apt_rows["0501"]["id"], "0911000501", "ACTIVE"),
            ("H0602", apt_rows["0602"]["id"], "0911000602", "ACTIVE"),
            ("H0803", apt_rows["0803"]["id"], "0911000803", "ACTIVE"),
            ("H0904", apt_rows["0904"]["id"], "0911000904", "ACTIVE"),
            ("H1001", apt_rows["1001"]["id"], "0911001001", "ACTIVE"),
            ("H1102", apt_rows["1102"]["id"], "0911001102", "ACTIVE"),
            ("H1201", apt_rows["1201"]["id"], "0912345678", "ACTIVE"),
            ("H1202", apt_rows["1202"]["id"], "0987654321", "ACTIVE"),
            ("H1205", apt_rows["1205"]["id"], "0911001205", "ACTIVE"),
            ("H1501", apt_rows["1501"]["id"], "0911001501", "ACTIVE"),
            ("H1603", apt_rows["1603"]["id"], "0911001603", "ACTIVE"),
            ("H1802", apt_rows["1802"]["id"], "0911001802", "ACTIVE"),
            ("H2001", apt_rows["2001"]["id"], "0911002001", "ACTIVE"),
            ("H2404", apt_rows["2404"]["id"], "0911002404", "ACTIVE"),
            ("H3001", apt_rows["3001"]["id"], "0911003001", "ACTIVE"),
        ]
        conn.executemany(
            "INSERT INTO households (household_code, apartment_id, head_resident_id, phone, status) VALUES (?, ?, NULL, ?, ?)",
            [(code, aid, encrypt_field(phone), st) for code, aid, phone, st in households],
        )
        hh_rows = {
            r["household_code"]: r["id"]
            for r in conn.execute("SELECT id, household_code FROM households").fetchall()
        }

        # 3. Nhân khẩu (32 nhân khẩu đa dạng độ tuổi & tình trạng cư trú)
        residents = [
            # H0501
            ("Phạm Minh Tuấn", "1982-03-14", "Nam", "001082005011", "Chủ hộ", hh_rows["H0501"], "THUONG_TRU"),
            ("Nguyễn Thị Lan", "1985-07-22", "Nữ", "001185005012", "Vợ", hh_rows["H0501"], "THUONG_TRU"),
            ("Phạm Bảo Ngọc", "2016-09-10", "Nữ", None, "Con", hh_rows["H0501"], "THUONG_TRU"),
            # H0602
            ("Trần Quốc Bảo", "1978-11-05", "Nam", "001078006021", "Chủ hộ", hh_rows["H0602"], "THUONG_TRU"),
            ("Lê Thu Hương", "1981-02-19", "Nữ", "001181006022", "Vợ", hh_rows["H0602"], "THUONG_TRU"),
            # H0803
            ("Đỗ Văn Hùng", "1958-05-01", "Nam", "001058008031", "Chủ hộ", hh_rows["H0803"], "THUONG_TRU"),
            ("Hoàng Thị Mai", "1962-12-12", "Nữ", "001162008032", "Vợ", hh_rows["H0803"], "THUONG_TRU"),
            # H0904
            ("Vũ Đức Mạnh", "1991-06-25", "Nam", "001091009041", "Chủ hộ", hh_rows["H0904"], "THUONG_TRU"),
            ("Vũ Minh Châu", "2020-04-18", "Nữ", None, "Con", hh_rows["H0904"], "THUONG_TRU"),
            # H1001
            ("Bùi Thanh Hải", "1987-08-30", "Nam", "001087010011", "Chủ hộ", hh_rows["H1001"], "THUONG_TRU"),
            ("Ngô Phương Thảo", "1990-10-15", "Nữ", "001190010012", "Vợ", hh_rows["H1001"], "THUONG_TRU"),
            # H1102
            ("Nguyễn Hữu Phước", "1975-01-08", "Nam", "001075011021", "Chủ hộ", hh_rows["H1102"], "THUONG_TRU"),
            ("Nguyễn Thảo Vy", "2004-08-21", "Nữ", "001304011022", "Con", hh_rows["H1102"], "TAM_VANG"),
            # H1201 (Tài khoản mẫu cudan1201)
            ("Nguyễn Văn An", "1985-04-12", "Nam", "001085000001", "Chủ hộ", hh_rows["H1201"], "THUONG_TRU"),
            ("Trần Thị Bình", "1988-09-20", "Nữ", "001188000002", "Vợ", hh_rows["H1201"], "THUONG_TRU"),
            ("Nguyễn Minh Khang", "2007-06-15", "Nam", "001207000003", "Con", hh_rows["H1201"], "THUONG_TRU"),
            ("Nguyễn Gia Hân", "2019-11-02", "Nữ", None, "Con", hh_rows["H1201"], "THUONG_TRU"),
            # H1202 (Tài khoản mẫu cudan1202)
            ("Lê Hoàng Nam", "1990-01-18", "Nam", "001090000004", "Chủ hộ", hh_rows["H1202"], "THUONG_TRU"),
            ("Phạm Khánh Linh", "1993-05-27", "Nữ", "001193000005", "Vợ", hh_rows["H1202"], "THUONG_TRU"),
            ("Lê Tuấn Kiệt", "2002-03-09", "Nam", "001202000006", "Khách tạm trú", hh_rows["H1202"], "TAM_TRU"),
            # H1205
            ("Hoàng Anh Dũng", "1983-07-04", "Nam", "001083012051", "Chủ hộ", hh_rows["H1205"], "THUONG_TRU"),
            ("Đặng Thu Trang", "1986-11-28", "Nữ", "001186012052", "Vợ", hh_rows["H1205"], "THUONG_TRU"),
            # H1501
            ("Trịnh Quang Vinh", "1972-09-14", "Nam", "001072015011", "Chủ hộ", hh_rows["H1501"], "THUONG_TRU"),
            ("Trịnh Ngọc Ánh", "2008-12-01", "Nữ", "001308015012", "Con", hh_rows["H1501"], "THUONG_TRU"),
            # H1603
            ("Phan Văn Sơn", "1994-04-07", "Nam", "001094016031", "Chủ hộ", hh_rows["H1603"], "THUONG_TRU"),
            ("Lý Minh Thư", "1996-02-14", "Nữ", "001196016032", "Khách tạm trú", hh_rows["H1603"], "TAM_TRU"),
            # H1802
            ("Cao Xuân Thành", "1965-06-19", "Nam", "001065018021", "Chủ hộ", hh_rows["H1802"], "THUONG_TRU"),
            ("Nguyễn Bích Thủy", "1968-08-23", "Nữ", "001168018022", "Vợ", hh_rows["H1802"], "THUONG_TRU"),
            # H2001
            ("Đinh Gia Huy", "1980-10-10", "Nam", "001080020011", "Chủ hộ", hh_rows["H2001"], "THUONG_TRU"),
            # H2404
            ("Dương Hải Yến", "1989-12-16", "Nữ", "001189024041", "Chủ hộ", hh_rows["H2404"], "THUONG_TRU"),
            # H3001
            ("Vương Quốc Khánh", "1977-09-02", "Nam", "001077030011", "Chủ hộ", hh_rows["H3001"], "THUONG_TRU"),
            ("Vương Khánh An", "2014-01-20", "Nữ", None, "Con", hh_rows["H3001"], "THUONG_TRU"),
        ]
        conn.executemany(
            """
            INSERT INTO residents (full_name, date_of_birth, gender, id_number, id_number_hash, relationship, household_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (name, dob, gender, encrypt_field(cccd), blind_index(cccd, "cccd"), rel, hhid, st)
                for name, dob, gender, cccd, rel, hhid, st in residents
            ],
        )

        # Gán chủ hộ cho từng hộ gia đình
        head_rows = conn.execute(
            "SELECT id, household_id FROM residents WHERE relationship = 'Chủ hộ'"
        ).fetchall()
        for hr in head_rows:
            conn.execute(
                "UPDATE households SET head_resident_id = ? WHERE id = ?",
                (hr["id"], hr["household_id"]),
            )

        # 4. Hồ sơ tạm trú / tạm vắng mẫu
        res_by_name = {
            r["full_name"]: r["id"]
            for r in conn.execute("SELECT id, full_name FROM residents").fetchall()
        }
        conn.executemany(
            "INSERT INTO residence_records (resident_id, type, from_date, to_date, address, reason, status) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE')",
            [
                (res_by_name["Lê Tuấn Kiệt"], "TAM_TRU", "2026-10-01", "2027-03-31", "Căn 1202, Chung cư BlueMoon", "Em trai đến ở cùng đi làm tại Hà Nội"),
                (res_by_name["Lý Minh Thư"], "TAM_TRU", "2026-11-01", "2027-05-01", "Căn 1603, Chung cư BlueMoon", "Thuê ở dài hạn theo hợp đồng"),
                (res_by_name["Nguyễn Thảo Vy"], "TAM_VANG", "2026-09-05", "2027-01-30", "Quận 7, TP. Hồ Chí Minh", "Đi thực tập tại TP. Hồ Chí Minh"),
            ],
        )

        # 5. Tài khoản người dùng (5 tài khoản: Admin, Thủ quỹ, 2 Cư dân hoạt động, 1 Cư dân chờ duyệt)
        seed_users = [
            ("admin_bqt", pw_hash, "Trưởng Ban Quản Trị", "bqt@bluemoon.vn", "0901000001", "ADMIN_BQT", "ACTIVE", None),
            ("thuquy", pw_hash, "Kế toán Thu Quỹ", "thuquy@bluemoon.vn", "0901000002", "THU_QUY", "ACTIVE", None),
            ("cudan1201", pw_hash, "Nguyễn Văn An", "an.nv@bluemoon.vn", "0912345678", "CU_DAN", "ACTIVE", hh_rows["H1201"]),
            ("cudan1202", pw_hash, "Lê Hoàng Nam", "nam.lh@bluemoon.vn", "0987654321", "CU_DAN", "ACTIVE", hh_rows["H1202"]),
            ("cudan1205", pw_hash, "Hoàng Anh Dũng", "dung.ha@bluemoon.vn", "0911001205", "CU_DAN", "PENDING", hh_rows["H1205"]),
        ]
        conn.executemany(
            """
            INSERT INTO users (username, password_hash, full_name, email, phone, role, status, household_id, failed_login_attempts, token_version)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 1)
            """,
            [
                (u, ph, fn, encrypt_field(em), encrypt_field(phn), rl, st, hhid)
                for u, ph, fn, em, phn, rl, st, hhid in seed_users
            ],
        )
        user_by_name = {
            r["username"]: r["id"]
            for r in conn.execute("SELECT id, username FROM users").fetchall()
        }
        admin_id = user_by_name["admin_bqt"]
        treasurer_id = user_by_name["thuquy"]

        # 6. Danh mục khoản thu (2 khoản bắt buộc theo m², 3 quỹ tự nguyện)
        conn.executemany(
            """
            INSERT INTO fee_categories (name, type, unit_price, start_date, end_date, due_day, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("Phí dịch vụ chung cư", "BAT_BUOC_DIEN_TICH", "6000.00", "2026-01-01", None, 25, "ACTIVE"),
                ("Phí quản lý chung cư", "BAT_BUOC_DIEN_TICH", "7000.00", "2026-01-01", None, 25, "ACTIVE"),
                ("Quỹ vì người nghèo 2026", "TU_NGUYEN", "0.00", "2026-10-01", "2026-12-31", None, "ACTIVE"),
                ("Quỹ biển đảo Việt Nam 2026", "TU_NGUYEN", "0.00", "2026-10-01", "2026-12-31", None, "ACTIVE"),
                ("Quỹ khuyến học & Trung thu", "TU_NGUYEN", "0.00", "2026-09-01", "2026-12-31", None, "ACTIVE"),
            ],
        )
        backfill_fee_category_prices(conn)
        fee_rows = {
            r["name"]: r
            for r in conn.execute("SELECT id, name, unit_price FROM fee_categories").fetchall()
        }
        svc_fee = fee_rows["Phí dịch vụ chung cư"]
        mgt_fee = fee_rows["Phí quản lý chung cư"]
        fund_poor = fee_rows["Quỹ vì người nghèo 2026"]["id"]
        fund_sea = fee_rows["Quỹ biển đảo Việt Nam 2026"]["id"]
        fund_edu = fee_rows["Quỹ khuyến học & Trung thu"]["id"]

        # 7. Kỳ thu phí 6 tháng (2026-06 .. 2026-11) & thanh toán thực tế
        hh_list = conn.execute(
            """
            SELECT h.id AS hh_id, h.household_code, a.area
            FROM households h
            JOIN apartments a ON a.id = h.apartment_id
            ORDER BY h.id
            """
        ).fetchall()

        receipt_seq = 1
        months = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
        delinquent_hhs = {"H1205", "H1603", "H2404"}

        for m_idx, month in enumerate(months):
            due_date = f"{month}-25"
            is_closed_month = m_idx < 5  # 06..10 đã chốt sổ, 11 đang mở
            total_rec = Decimal("0.00")
            total_col = Decimal("0.00")

            for h_idx, hh in enumerate(hh_list):
                area = Decimal(hh["area"])
                for fee in (svc_fee, mgt_fee):
                    unit_price = Decimal(fee["unit_price"])
                    amount = (area * unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                    # Kiểm tra nợ kỳ trước (từ tháng 10 chuyển sang tháng 11 cho vài hộ mẫu)
                    prev_debt = Decimal("0.00")
                    if month == "2026-11" and hh["household_code"] in ("H1205", "H1603"):
                        prev_row = conn.execute(
                            """
                            SELECT amount, paid_amount FROM invoices
                            WHERE household_id = ? AND fee_category_id = ? AND billing_month = '2026-10'
                            """,
                            (hh["hh_id"], fee["id"]),
                        ).fetchone()
                        if prev_row:
                            prev_debt = Decimal(prev_row["amount"]) - Decimal(prev_row["paid_amount"])

                    # Xác định trạng thái thanh toán mẫu
                    paid = Decimal("0.00")
                    status = "UNPAID"
                    if is_closed_month:
                        if month == "2026-10" and hh["household_code"] in ("H1205", "H1603"):
                            if hh["household_code"] == "H1205" and fee["id"] == mgt_fee["id"]:
                                paid = Decimal("200000.00")
                                status = "PARTIAL"
                            else:
                                paid = Decimal("0.00")
                                status = "UNPAID"
                        else:
                            paid = amount
                            status = "PAID"
                    else:
                        # Tháng 2026-11 đang mở: đa số đã đóng, vài hộ đóng một phần hoặc chưa đóng
                        if hh["household_code"] == "H1201":
                            if fee["id"] == svc_fee["id"]:
                                paid = amount
                                status = "PAID"
                            else:
                                paid = Decimal("200000.00")
                                status = "PARTIAL"
                        elif hh["household_code"] == "H1202":
                            paid = Decimal("0.00")
                            status = "UNPAID"
                        elif hh["household_code"] in delinquent_hhs:
                            paid = Decimal("0.00")
                            status = "UNPAID"
                        elif h_idx % 4 == 0:
                            paid = (amount / Decimal("2")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                            status = "PARTIAL"
                        else:
                            paid = amount
                            status = "PAID"

                    cur = conn.execute(
                        """
                        INSERT INTO invoices (household_id, fee_category_id, billing_month, area, unit_price, amount, previous_debt, paid_amount, due_date, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            hh["hh_id"],
                            fee["id"],
                            month,
                            _dec(area),
                            _dec(unit_price),
                            _dec(amount),
                            _dec(prev_debt),
                            _dec(paid),
                            due_date,
                            status,
                        ),
                    )
                    inv_id = cur.lastrowid
                    total_rec += amount
                    total_col += paid

                    if paid > Decimal("0.00"):
                        method = "BANK_TRANSFER" if h_idx % 2 == 0 else "CASH"
                        ref = f"VCB{month.replace('-', '')}{receipt_seq:04d}" if method == "BANK_TRANSFER" else None
                        day_paid = 12 + (h_idx % 10)
                        conn.execute(
                            """
                            INSERT INTO payments (receipt_code, household_id, invoice_id, fee_category_id, amount, method, reference_code, paid_at, collector_id, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'CONFIRMED')
                            """,
                            (
                                f"BL-{receipt_seq:06d}",
                                hh["hh_id"],
                                inv_id,
                                fee["id"],
                                _dec(paid),
                                method,
                                ref,
                                f"{month}-{day_paid:02d} 09:{15 + (receipt_seq % 40):02d}:00",
                                treasurer_id,
                            ),
                        )
                        receipt_seq += 1

            if is_closed_month:
                rem = (total_rec - total_col).max(Decimal("0.00"))
                conn.execute(
                    """
                    INSERT INTO debt_closings (billing_month, total_receivable, total_collected, total_remaining, closed_by, closed_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        month,
                        _dec(total_rec),
                        _dec(total_col),
                        _dec(rem),
                        treasurer_id,
                        f"{month}-28 17:30:00",
                    ),
                )

        # Giao dịch chuyển khoản chờ đối soát (UC013 -> UC014)
        inv_1202_svc = conn.execute(
            "SELECT id, amount FROM invoices WHERE household_id = ? AND fee_category_id = ? AND billing_month = '2026-11'",
            (hh_rows["H1202"], svc_fee["id"]),
        ).fetchone()
        if inv_1202_svc:
            conn.execute(
                """
                INSERT INTO payments (receipt_code, household_id, invoice_id, fee_category_id, amount, method, reference_code, paid_at, collector_id, status)
                VALUES (?, ?, ?, ?, ?, 'BANK_TRANSFER', ?, '2026-11-26 14:20:00', NULL, 'PENDING_RECONCILIATION')
                """,
                ("CK-PEND01", hh_rows["H1202"], inv_1202_svc["id"], svc_fee["id"], inv_1202_svc["amount"], "FT2633099881"),
            )

        inv_1201_mgt = conn.execute(
            "SELECT id FROM invoices WHERE household_id = ? AND fee_category_id = ? AND billing_month = '2026-11'",
            (hh_rows["H1201"], mgt_fee["id"]),
        ).fetchone()
        if inv_1201_mgt:
            conn.execute(
                """
                INSERT INTO payments (receipt_code, household_id, invoice_id, fee_category_id, amount, method, reference_code, paid_at, collector_id, status)
                VALUES (?, ?, ?, ?, '150000.00', 'BANK_TRANSFER', ?, '2026-11-27 10:05:00', NULL, 'PENDING_RECONCILIATION')
                """,
                ("CK-PEND02", hh_rows["H1201"], inv_1201_mgt["id"], mgt_fee["id"], "FT2633112045"),
            )

        # Đóng góp tự nguyện mẫu (UC014)
        voluntary_donations = [
            (hh_rows["H1201"], fund_poor, "300000.00", "CASH", None, "2026-11-10 10:00:00"),
            (hh_rows["H1202"], fund_poor, "200000.00", "BANK_TRANSFER", "DON-POOR-1202", "2026-11-12 15:20:00"),
            (hh_rows["H3001"], fund_poor, "1000000.00", "BANK_TRANSFER", "DON-POOR-3001", "2026-11-14 09:40:00"),
            (hh_rows["H0501"], fund_sea, "200000.00", "CASH", None, "2026-11-15 16:10:00"),
            (hh_rows["H1201"], fund_sea, "250000.00", "BANK_TRANSFER", "DON-SEA-1201", "2026-11-16 11:30:00"),
            (hh_rows["H2001"], fund_sea, "500000.00", "CASH", None, "2026-11-18 14:45:00"),
            (hh_rows["H0904"], fund_edu, "300000.00", "CASH", None, "2026-10-20 09:00:00"),
            (hh_rows["H1501"], fund_edu, "500000.00", "BANK_TRANSFER", "DON-EDU-1501", "2026-10-22 10:15:00"),
        ]
        for hh_id, f_id, amt, method, ref, dt in voluntary_donations:
            conn.execute(
                """
                INSERT INTO payments (receipt_code, household_id, invoice_id, fee_category_id, amount, method, reference_code, paid_at, collector_id, status)
                VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, 'CONFIRMED')
                """,
                (f"BL-{receipt_seq:06d}", hh_id, f_id, amt, method, ref, dt, treasurer_id),
            )
            receipt_seq += 1

        # 8. Ticket phản ánh / đề xuất cập nhật (UC008 - UC009)
        ticket_1_data = json.dumps(
            {
                "action": "ADD_RESIDENT",
                "full_name": "Nguyễn Thị Hoa",
                "date_of_birth": "1960-05-14",
                "gender": "Nữ",
                "id_number": "001160009911",
                "relationship": "Mẹ đẻ",
                "status": "THUONG_TRU",
            },
            ensure_ascii=False,
        )
        ticket_2_data = json.dumps(
            {
                "action": "REGISTER_RESIDENCE",
                "resident_id": res_by_name["Lê Tuấn Kiệt"],
                "type": "TAM_TRU",
                "from_date": "2026-12-01",
                "to_date": "2027-06-30",
                "reason": "Gia hạn tạm trú thêm 6 tháng",
            },
            ensure_ascii=False,
        )
        conn.executemany(
            """
            INSERT INTO tickets (type, title, content, household_id, author_id, proposed_data, status, response, handler_id, created_at, responded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    "NHAN_KHAU",
                    "Đề nghị bổ sung nhân khẩu mẹ đẻ về ở cùng",
                    "Gia đình căn hộ 1201 xin bổ sung thông tin bà Nguyễn Thị Hoa chuyển đến sinh sống thường xuyên.",
                    hh_rows["H1201"],
                    user_by_name["cudan1201"],
                    ticket_1_data,
                    "PENDING",
                    None,
                    None,
                    "2026-11-25 09:30:00",
                    None,
                ),
                (
                    "TAM_TRU_TAM_VANG",
                    "Đăng ký gia hạn tạm trú cho Lê Tuấn Kiệt",
                    "Đề nghị BQT xác nhận gia hạn hồ sơ tạm trú tại căn 1202 đến hết tháng 06/2027.",
                    hh_rows["H1202"],
                    user_by_name["cudan1202"],
                    ticket_2_data,
                    "PENDING",
                    None,
                    None,
                    "2026-11-26 11:15:00",
                    None,
                ),
                (
                    "SAI_PHI",
                    "Hỏi về đối soát khoản chuyển khoản phí dịch vụ T11",
                    "Tôi đã chuyển khoản phí dịch vụ tháng 11 với mã FT2633099881, nhờ Thủ quỹ kiểm tra xác nhận.",
                    hh_rows["H1202"],
                    user_by_name["cudan1202"],
                    None,
                    "PENDING",
                    None,
                    None,
                    "2026-11-26 14:30:00",
                    None,
                ),
                (
                    "HO_CAN_HO",
                    "Cập nhật số điện thoại liên hệ của hộ 1201",
                    "Xác nhận số điện thoại chính thức nhận thông báo thu phí là 0912345678.",
                    hh_rows["H1201"],
                    user_by_name["cudan1201"],
                    None,
                    "APPROVED",
                    "BQT đã kiểm tra và cập nhật thông tin liên hệ.",
                    admin_id,
                    "2026-11-10 08:20:00",
                    "2026-11-10 10:05:00",
                ),
            ],
        )

        # 9. Thông báo & Nội quy chung cư (UC017 - UC018)
        conn.executemany(
            """
            INSERT INTO notifications (title, content, type, target_group, related_entity_id, publisher_id, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'PUBLISHED', ?)
            """,
            [
                (
                    "Nội quy sinh hoạt & Quản lý vận hành Chung cư BlueMoon",
                    "1. Tuân thủ giữ gìn vệ sinh chung, bỏ rác đúng nơi quy định theo khung giờ.\n"
                    "2. Không gây tiếng ồn lớn sau 22:00 hàng ngày tại khu vực 24 tầng nhà ở và tầng penthouse.\n"
                    "3. Cư dân có người thân lưu trú từ 30 ngày trở lên vui lòng gửi yêu cầu khai báo tạm trú qua hệ thống.\n"
                    "4. Hoàn thành nghĩa vụ đóng phí dịch vụ và phí quản lý trước ngày 25 hàng tháng.",
                    "NOI_QUY",
                    "ALL",
                    None,
                    admin_id,
                    "2026-01-05 08:00:00",
                ),
                (
                    "Thông báo phát hành kỳ thu phí tháng 11/2026",
                    "Ban Quản trị thông báo phát hành Phí dịch vụ (6.000 đ/m²) và Phí quản lý (7.000 đ/m²) kỳ 11/2026. "
                    "Hạn hoàn thành đến hết ngày 25/11/2026. Quý cư dân có thể nộp trực tiếp tại phòng Thủ quỹ hoặc chuyển khoản kèm mã căn hộ.",
                    "PHAT_HANH_PHI",
                    "CU_DAN",
                    None,
                    admin_id,
                    "2026-11-01 08:30:00",
                ),
                (
                    "Phát động đợt quyên góp Quỹ Vì người nghèo & Quỹ Biển đảo 2026",
                    "Hưởng ứng lời kêu gọi của UBND Phường và Tổ dân phố, BQT phát động đợt đóng góp tự nguyện đến hết 31/12/2026. "
                    "Mọi khoản đóng góp được ghi nhận minh bạch và công khai không kèm thông tin nhạy cảm theo Nghị định 13/2023/NĐ-CP.",
                    "THONG_BAO",
                    "ALL",
                    None,
                    admin_id,
                    "2026-11-03 09:00:00",
                ),
                (
                    "Lịch bảo trì hệ thống thang máy tháp A/B định kỳ",
                    "Đội kỹ thuật tiến hành bảo dưỡng thang máy từ 09:00 đến 11:30 ngày 29/11/2026. Trong thời gian này mỗi sảnh giữ 02 thang vận hành luân phiên.",
                    "THONG_BAO",
                    "ALL",
                    None,
                    admin_id,
                    "2026-11-24 16:00:00",
                ),
                (
                    "Thông báo xác nhận thanh toán phí dịch vụ T11/2026",
                    "Hệ thống đã ghi nhận hộ H1201 hoàn thành 100% Phí dịch vụ chung cư kỳ 2026-11.",
                    "XAC_NHAN_THANH_TOAN",
                    f"HOUSEHOLD:{hh_rows['H1201']}",
                    None,
                    treasurer_id,
                    "2026-11-18 09:45:00",
                ),
            ],
        )

        # 10. Nhật ký hệ thống ban đầu (UC019)
        conn.executemany(
            "INSERT INTO audit_logs (user_id, action, target, result, is_alert, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (admin_id, "SYSTEM_INIT", "database:bluemoon", "SEED_COMPLETE", 0, "2026-11-01 08:00:00"),
                (treasurer_id, "ISSUE_BILLING", "month:2026-11", "COUNT:30", 0, "2026-11-01 08:30:00"),
                (treasurer_id, "DEBT_CLOSE", "month:2026-10", "CLOSED_OK", 0, "2026-10-28 17:30:00"),
                (user_by_name["cudan1202"], "TRANSFER_SUBMIT", "receipt:CK-PEND01", "PENDING_RECONCILIATION", 0, "2026-11-26 14:20:00"),
            ],
        )

    if isinstance(conn, sqlite3.Connection):
        _create_sqlite_seed_backup(conn, admin_id)


def _create_sqlite_seed_backup(conn: sqlite3.Connection, admin_id: int) -> None:
    """Tạo hồ sơ sao lưu mẫu từ tệp SQLite thực tế (UC020)."""
    backup_dir = get_backup_dir()
    snap_name = "bluemoon_init_20261101.db"
    snap_path = backup_dir / snap_name
    if not snap_path.exists():
        dst = sqlite3.connect(str(snap_path))
        try:
            conn.backup(dst)
        finally:
            dst.close()
    with transaction(conn):
        conn.execute(
            "INSERT INTO backups (file_name, type, status, created_by, created_at) VALUES (?, 'AUTO', 'VERIFIED', ?, '2026-11-01 23:00:00')",
            (snap_name, admin_id),
        )
