"""Tầng Service xử lý Tài khoản, Đăng ký, Đăng nhập/Đăng xuất, Hồ sơ & Phân quyền RBAC (UC001 - UC004)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.core.config import MAX_FAILED_LOGIN, ROLE_ADMIN, ROLE_RESIDENT, ROLE_TREASURER
from app.core.crypto import encrypt_field
from app.core.formatting import local_now_iso, validate_email, validate_phone
from app.core.security import (
    AuthError,
    ConflictError,
    NotFoundError,
    ValidationError,
    hash_password,
    require_active_user,
    require_role,
    validate_password_policy,
    verify_password,
)
from app.dao import auth_dao, base_dao
from app.db.database import db_session, transaction
from app.services.notification_service import publish_event_notification
from app.services.system_service import log_action, log_action_safe

VALID_ROLES = {ROLE_ADMIN, ROLE_TREASURER, ROLE_RESIDENT}
VALID_STATUSES = {"PENDING", "ACTIVE", "LOCKED", "DISABLED", "REJECTED"}
GENERIC_LOGIN_ERROR = "Tên đăng nhập hoặc mật khẩu chưa đúng."


def _sanitize_user(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    d = dict(row)
    d.pop("password_hash", None)
    return d


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    with db_session() as conn:
        row = auth_dao.find_user_with_household_by_id(conn, user_id)
    return _sanitize_user(row)


def get_authenticated_user(token_payload: dict[str, Any] | None) -> dict[str, Any] | None:
    """Xác thực phiên phía máy chủ: kiểm tra jti chưa bị thu hồi và token_version còn khớp (UC002, NFR-02)."""
    if not token_payload:
        return None
    uid = token_payload.get("uid")
    if not uid:
        return None
    jti = token_payload.get("jti")
    tok_ver = token_payload.get("ver")
    with db_session() as conn:
        if jti and auth_dao.is_session_jti_revoked(conn, str(jti)):
            return None
        row = auth_dao.find_user_with_household_by_id(conn, int(uid))
        if not row:
            return None
        if tok_ver is not None and int(row.get("token_version") or 1) != int(tok_ver):
            return None
    return _sanitize_user(row)


# --- UC001: Đăng ký tài khoản ---
def register_account(data: dict[str, Any]) -> dict[str, Any]:
    username = (data.get("username") or "").strip()
    full_name = (data.get("full_name") or "").strip()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    email = validate_email(data.get("email"), field="email")
    phone = validate_phone(data.get("phone"), field="phone")
    household_code = (data.get("household_code") or "").strip()

    if not username:
        raise ValidationError("Vui lòng nhập Tên đăng nhập.", field="username")
    if len(username) < 4:
        raise ValidationError("Tên đăng nhập phải có ít nhất 4 ký tự.", field="username")
    if not full_name:
        raise ValidationError("Vui lòng nhập Họ và tên.", field="full_name")
    validate_password_policy(password, field="password")
    if password != confirm_password:
        raise ValidationError("Mật khẩu xác nhận không khớp.", field="confirm_password")

    with db_session() as conn:
        if auth_dao.find_user_by_username(conn, username):
            raise ConflictError("Tên đăng nhập đã tồn tại trong hệ thống.", field="username")
        hh_id = None
        if household_code:
            hh_id = auth_dao.find_household_id_by_code_or_apartment(conn, household_code)
            if hh_id is None:
                raise ValidationError(
                    f"Không tìm thấy mã hộ hoặc số căn hộ '{household_code}'.",
                    field="household_code",
                )

    pw_hash = hash_password(password)
    with transaction() as conn:
        uid = auth_dao.insert_user(
            conn,
            username=username,
            password_hash=pw_hash,
            full_name=full_name,
            email_enc=encrypt_field(email),
            phone_enc=encrypt_field(phone),
            role=ROLE_RESIDENT,
            status="PENDING",
            household_id=hh_id,
            created_at=local_now_iso(),
        )
        log_action(conn, uid, "REGISTER_REQUEST", f"user:{username}", "PENDING", is_alert=False)
        publish_event_notification(
            conn,
            f"Yêu cầu đăng ký tài khoản mới: {username}",
            f"Người dùng {full_name} ({username}) vừa gửi yêu cầu đăng ký tài khoản cư dân. Vui lòng xác minh và phê duyệt.",
            "THONG_BAO",
            ROLE_ADMIN,
            related_entity_id=uid,
            publisher_id=uid,
        )
    return get_user_by_id(uid)  # type: ignore[return-value]


# --- UC002: Đăng nhập & Đăng xuất ---
def login(username: str | None, plain_password: str | None) -> dict[str, Any]:
    uname = (username or "").strip()
    pwd = plain_password or ""
    if not uname:
        raise ValidationError("Vui lòng nhập Tên đăng nhập.", field="username")
    if not pwd:
        raise ValidationError("Vui lòng nhập Mật khẩu.", field="password")

    with db_session() as conn:
        user = auth_dao.find_user_by_username(conn, uname)

    if not user:
        log_action_safe(None, "LOGIN_FAIL", f"user:{uname}", "UNKNOWN_USER", is_alert=False)
        raise AuthError(GENERIC_LOGIN_ERROR)

    status = user["status"]
    if status == "PENDING":
        log_action_safe(user["id"], "LOGIN_DENIED", f"user:{uname}", "STATUS:PENDING", is_alert=False)
        raise AuthError("Tài khoản đang chờ Ban Quản trị xác minh và phê duyệt.")
    if status in ("REJECTED", "DISABLED"):
        log_action_safe(user["id"], "LOGIN_DENIED", f"user:{uname}", f"STATUS:{status}", is_alert=True)
        raise AuthError("Tài khoản đã bị từ chối hoặc vô hiệu hóa. Vui lòng liên hệ Ban Quản trị.")
    if status == "LOCKED":
        log_action_safe(user["id"], "LOGIN_DENIED", f"user:{uname}", "ACCOUNT_LOCKED", is_alert=True)
        raise AuthError("Tài khoản đã bị khóa do nhập sai quá 5 lần hoặc bị BQT tạm khóa.")

    if not verify_password(pwd, user["password_hash"]):
        next_attempts = int(user["failed_login_attempts"]) + 1
        should_lock = next_attempts >= MAX_FAILED_LOGIN
        new_status = "LOCKED" if should_lock else user["status"]
        with transaction() as conn:
            auth_dao.update_login_failure(conn, int(user["id"]), next_attempts, new_status)
            log_action(
                conn,
                user["id"],
                "LOCK_ACCOUNT" if should_lock else "LOGIN_FAIL",
                f"user:{uname}",
                f"FAILED_ATTEMPT_{next_attempts}",
                is_alert=should_lock,
            )
            if should_lock:
                publish_event_notification(
                    conn,
                    f"Cảnh báo khóa tài khoản {uname}",
                    # Nêu thời điểm để lần khóa sau không bị coi là thông báo trùng.
                    f"Tài khoản {uname} ({user['full_name']}) đã bị tự động khóa sau {MAX_FAILED_LOGIN} lần đăng nhập sai "
                    f"liên tiếp, lúc {datetime.now():%H:%M:%S ngày %d/%m/%Y}.",
                    "CANH_BAO",
                    ROLE_ADMIN,
                    related_entity_id=user["id"],
                    publisher_id=None,
                )
        if should_lock:
            raise AuthError("Tài khoản đã bị khóa tự động do nhập sai mật khẩu 5 lần liên tiếp.")
        # UC002 luồng 2a: thông báo lỗi chung, không tiết lộ tài khoản tồn tại hay số lần còn lại
        raise AuthError(GENERIC_LOGIN_ERROR)

    with transaction() as conn:
        auth_dao.reset_login_failures(conn, int(user["id"]))
        log_action(conn, user["id"], "LOGIN_SUCCESS", f"user:{uname}", f"ROLE:{user['role']}", is_alert=False)

    return get_user_by_id(int(user["id"]))  # type: ignore[return-value]


def logout(actor: dict[str, Any] | None, token_jti: str | None = None) -> None:
    if token_jti:
        try:
            with transaction() as conn:
                auth_dao.revoke_session_jti(conn, str(token_jti), local_now_iso())
        except Exception:
            pass
    if actor:
        log_action_safe(actor["id"], "LOGOUT", f"user:{actor['username']}", "OK", is_alert=False)


# --- UC003: Quản lý hồ sơ cá nhân & đổi mật khẩu ---
def get_profile(actor: dict[str, Any] | None) -> dict[str, Any]:
    u = require_active_user(actor)
    profile = get_user_by_id(int(u["id"]))
    if not profile:
        raise NotFoundError("Không tìm thấy thông tin tài khoản.")
    return profile


def update_profile(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    u = require_active_user(actor)
    full_name = (data.get("full_name") or "").strip()
    if not full_name:
        raise ValidationError("Họ tên hiển thị không được để trống.", field="full_name")
    email = validate_email(data.get("email"), field="email")
    phone = validate_phone(data.get("phone"), field="phone")

    with transaction() as conn:
        auth_dao.update_user_profile(conn, int(u["id"]), full_name, encrypt_field(email), encrypt_field(phone))
        log_action(conn, u["id"], "PROFILE_UPDATE", f"user:{u['username']}", "OK", is_alert=False)
    return get_user_by_id(int(u["id"]))  # type: ignore[return-value]


def change_password(
    actor: dict[str, Any] | None,
    current_password: str | None,
    new_password: str | None,
    confirm_password: str | None,
) -> dict[str, Any]:
    u = require_active_user(actor)
    if not current_password:
        raise ValidationError("Vui lòng nhập mật khẩu hiện tại.", field="current_password")
    with db_session() as conn:
        row = auth_dao.find_user_by_id(conn, int(u["id"]))
    if not row or not verify_password(current_password, row["password_hash"]):
        raise ValidationError("Mật khẩu hiện tại không đúng.", field="current_password")

    validate_password_policy(new_password, field="new_password")
    if new_password != confirm_password:
        raise ValidationError("Mật khẩu mới và xác nhận không khớp.", field="confirm_password")
    if new_password == current_password:
        raise ValidationError("Mật khẩu mới phải khác mật khẩu hiện tại.", field="new_password")

    new_hash = hash_password(new_password or "")
    with transaction() as conn:
        auth_dao.update_user_password(conn, int(u["id"]), new_hash)
        log_action(conn, u["id"], "PASSWORD_CHANGE", f"user:{u['username']}", "OK", is_alert=False)
    return get_user_by_id(int(u["id"]))  # type: ignore[return-value]


# --- UC004 & UC001 (phê duyệt): Quản lý tài khoản & phân quyền (ADMIN_BQT) ---
def list_accounts(
    actor: dict[str, Any] | None,
    keyword: str | None = None,
    role: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    require_role(actor, ROLE_ADMIN)
    where = ["1=1"]
    params: list[Any] = []
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(u.username LIKE ? OR u.full_name LIKE ? OR COALESCE(h.household_code, '') LIKE ?)")
        params.extend([kw, kw, kw])
    if role and role.strip():
        where.append("u.role = ?")
        params.append(role.strip())
    if status and status.strip():
        where.append("u.status = ?")
        params.append(status.strip())

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total, pending_count, items = auth_dao.list_accounts_paginated(conn, where_sql, params, page_size, offset)

    return {
        "items": items,
        "total": int(total),
        "pending_count": int(pending_count),
        "page": page,
        "page_size": page_size,
    }


def _resolve_household_id(conn: Any, household_id: Any) -> int | None:
    if household_id is None or household_id == "":
        return None
    try:
        hh_id = int(household_id)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Mã hộ gia đình không hợp lệ.", field="household_id") from exc
    if not base_dao.fetch_one(conn, "SELECT id FROM households WHERE id = ?", (hh_id,)):
        raise ValidationError("Hộ gia đình được chọn không tồn tại.", field="household_id")
    return hh_id


def create_account_by_admin(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    username = (data.get("username") or "").strip()
    full_name = (data.get("full_name") or "").strip()
    role = (data.get("role") or "").strip()
    password = data.get("password") or ""
    email = validate_email(data.get("email"), field="email")
    phone = validate_phone(data.get("phone"), field="phone")

    if not username:
        raise ValidationError("Vui lòng nhập Tên đăng nhập.", field="username")
    if not full_name:
        raise ValidationError("Vui lòng nhập Họ và tên.", field="full_name")
    if role not in VALID_ROLES:
        raise ValidationError("Vai trò không hợp lệ.", field="role")
    validate_password_policy(password, field="password")

    with db_session() as conn:
        if auth_dao.find_user_by_username(conn, username):
            raise ConflictError("Tên đăng nhập đã tồn tại.", field="username")
        hh_id = _resolve_household_id(conn, data.get("household_id"))
        if role == ROLE_RESIDENT and hh_id is None:
            raise ValidationError("Tài khoản Cư dân bắt buộc phải liên kết với một Hộ gia đình.", field="household_id")

    with transaction() as conn:
        uid = auth_dao.insert_user(
            conn,
            username=username,
            password_hash=hash_password(password),
            full_name=full_name,
            email_enc=encrypt_field(email),
            phone_enc=encrypt_field(phone),
            role=role,
            status="ACTIVE",
            household_id=hh_id,
            created_at=local_now_iso(),
        )
        log_action(conn, admin["id"], "ACCOUNT_CREATE", f"user:{username}", f"ROLE:{role}", is_alert=False)
    return get_user_by_id(uid)  # type: ignore[return-value]


def update_account_by_admin(actor: dict[str, Any] | None, user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        target = auth_dao.find_user_by_id(conn, user_id)
        if not target:
            raise NotFoundError(f"Không tìm thấy tài khoản #{user_id}.")

        role = (data.get("role") or target["role"]).strip()
        status = (data.get("status") or target["status"]).strip()
        full_name = (data.get("full_name") if data.get("full_name") is not None else target["full_name"]).strip()
        if not full_name:
            raise ValidationError("Họ tên không được để trống.", field="full_name")
        if role not in VALID_ROLES:
            raise ValidationError("Vai trò không hợp lệ.", field="role")
        if status not in VALID_STATUSES:
            raise ValidationError("Trạng thái tài khoản không hợp lệ.", field="status")

        email = validate_email(data.get("email") if "email" in data else target["email"], field="email")
        phone = validate_phone(data.get("phone") if "phone" in data else target["phone"], field="phone")
        hh_id = _resolve_household_id(conn, data.get("household_id")) if "household_id" in data else target["household_id"]
        if role == ROLE_RESIDENT and hh_id is None:
            raise ValidationError("Tài khoản Cư dân bắt buộc phải gắn với Hộ gia đình.", field="household_id")

        was_active_admin = target["role"] == ROLE_ADMIN and target["status"] == "ACTIVE"
        will_remain_active_admin = role == ROLE_ADMIN and status == "ACTIVE"
        if was_active_admin and not will_remain_active_admin:
            if auth_dao.count_active_admins(conn, ROLE_ADMIN) <= 1:
                raise ConflictError("Không thể vô hiệu hóa hoặc hạ quyền quản trị viên hoạt động cuối cùng.")

    failed_attempts = 0 if status == "ACTIVE" else int(target["failed_login_attempts"])
    new_pw = data.get("new_password")
    pw_hash = target["password_hash"]
    bump_ver = bool(new_pw) or status in ("LOCKED", "DISABLED", "REJECTED") or role != target["role"]
    if new_pw:
        validate_password_policy(new_pw, field="new_password")
        pw_hash = hash_password(new_pw)

    with transaction() as conn:
        ver_expr = "token_version + 1" if bump_ver else "token_version"
        base_dao.execute_write(
            conn,
            f"""
            UPDATE users
            SET full_name = ?, email = ?, phone = ?, role = ?, status = ?, household_id = ?,
                failed_login_attempts = ?, password_hash = ?, token_version = {ver_expr}
            WHERE id = ?
            """,
            (full_name, encrypt_field(email), encrypt_field(phone), role, status, hh_id, failed_attempts, pw_hash, user_id),
        )
        log_action(conn, admin["id"], "ACCOUNT_UPDATE", f"user:{target['username']}", f"STATUS:{status},ROLE:{role}", is_alert=False)
    return get_user_by_id(user_id)  # type: ignore[return-value]


def _decide_registration(conn: Any, user_id: int, set_sql: str, params: tuple[Any, ...]) -> None:
    """Duyệt hoặc từ chối đúng một lần, chỉ với tài khoản đang chờ duyệt (UC004)."""
    changed = conn.execute(f"UPDATE users SET {set_sql} WHERE id = ? AND status = 'PENDING'", (*params, user_id))
    if changed.rowcount != 1:
        raise ConflictError("Tài khoản này không ở trạng thái chờ duyệt. Hãy dùng chức năng Sửa / Mở khóa.")


def approve_registration(
    actor: dict[str, Any] | None,
    user_id: int,
    role: str | None = None,
    household_id: Any = None,
) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        target = auth_dao.find_user_by_id(conn, user_id)
        if not target:
            raise NotFoundError(f"Không tìm thấy tài khoản #{user_id}.")
        assigned_role = (role or target["role"] or ROLE_RESIDENT).strip()
        if assigned_role not in VALID_ROLES:
            raise ValidationError("Vai trò không hợp lệ.", field="role")
        hh_id = _resolve_household_id(conn, household_id) if household_id not in (None, "") else target["household_id"]
        if assigned_role == ROLE_RESIDENT and hh_id is None:
            raise ValidationError("Tài khoản Cư dân bắt buộc phải liên kết với một Hộ gia đình hợp lệ.", field="household_id")

    with transaction() as conn:
        _decide_registration(
            conn, user_id, "role = ?, household_id = ?, status = 'ACTIVE', failed_login_attempts = 0",
            (assigned_role, hh_id),
        )
        log_action(conn, admin["id"], "REGISTER_APPROVE", f"user:{target['username']}", f"APPROVED:{assigned_role}", is_alert=False)
        publish_event_notification(
            conn,
            "Tài khoản đã được phê duyệt",
            f"Tài khoản {target['username']} đã được BQT kích hoạt thành công.",
            "THONG_BAO",
            f"USER:{user_id}",
            related_entity_id=user_id,
            publisher_id=admin["id"],
        )
    return get_user_by_id(user_id)  # type: ignore[return-value]


def reject_registration(actor: dict[str, Any] | None, user_id: int, reason: str | None) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError("Vui lòng nhập lý do từ chối đăng ký.", field="reason")
    with db_session() as conn:
        target = auth_dao.find_user_by_id(conn, user_id)
    if not target:
        raise NotFoundError(f"Không tìm thấy tài khoản #{user_id}.")

    with transaction() as conn:
        _decide_registration(conn, user_id, "status = 'REJECTED', token_version = token_version + 1", ())
        log_action(conn, admin["id"], "REGISTER_REJECT", f"user:{target['username']}", clean_reason, is_alert=False)
    return get_user_by_id(user_id)  # type: ignore[return-value]


def deactivate_account(actor: dict[str, Any] | None, user_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    if int(admin["id"]) == int(user_id):
        raise ConflictError("Không thể tự vô hiệu hóa tài khoản đang đăng nhập.")
    with db_session() as conn:
        target = auth_dao.find_user_by_id(conn, user_id)
        if not target:
            raise NotFoundError(f"Không tìm thấy tài khoản #{user_id}.")
        if target["role"] == ROLE_ADMIN and target["status"] == "ACTIVE":
            if auth_dao.count_active_admins(conn, ROLE_ADMIN) <= 1:
                raise ConflictError("Không thể vô hiệu hóa quản trị viên cuối cùng.")
        has_history = auth_dao.user_has_history(conn, user_id)

    with transaction() as conn:
        if has_history:
            base_dao.execute_write(conn, "UPDATE users SET status = 'DISABLED', token_version = token_version + 1 WHERE id = ?", (user_id,))
            log_action(conn, admin["id"], "ACCOUNT_DISABLE", f"user:{target['username']}", "SOFT_DISABLED", is_alert=False)
            return {"id": user_id, "action": "DISABLED", "message": f"Tài khoản {target['username']} có lịch sử hoạt động nên đã được vô hiệu hóa mềm."}
        base_dao.execute_write(conn, "DELETE FROM users WHERE id = ?", (user_id,))
        log_action(conn, admin["id"], "ACCOUNT_DELETE", f"user:{target['username']}", "DELETED", is_alert=False)
        return {"id": user_id, "action": "DELETED", "message": f"Đã xóa tài khoản {target['username']}."}
