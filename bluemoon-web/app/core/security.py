"""Bảo mật mật khẩu (PBKDF2), phiên đăng nhập ký số có thu hồi phía máy chủ và phân loại ngoại lệ chuẩn."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import SESSION_MAX_AGE_SECONDS, get_secret_key

PBKDF2_ITERATIONS = 310_000


class AppError(Exception):
    def __init__(
        self,
        message: str,
        status_code: int = 400,
        field: str | None = None,
        code: str | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field
        self.code = code or "APP_ERROR"
        self.details = details


class ValidationError(AppError):
    def __init__(self, message: str, field: str | None = None, details: Any = None) -> None:
        super().__init__(message, status_code=400, field=field, code="VALIDATION_ERROR", details=details)


class AuthError(AppError):
    def __init__(self, message: str = "Vui lòng đăng nhập để tiếp tục.", field: str | None = None) -> None:
        super().__init__(message, status_code=401, field=field, code="AUTH_ERROR")


class ForbiddenError(AppError):
    def __init__(self, message: str = "Bạn không có quyền thực hiện thao tác này.") -> None:
        super().__init__(message, status_code=403, code="FORBIDDEN")


class NotFoundError(AppError):
    def __init__(self, message: str = "Không tìm thấy dữ liệu yêu cầu.") -> None:
        super().__init__(message, status_code=404, code="NOT_FOUND")


class ConflictError(AppError):
    def __init__(self, message: str, field: str | None = None, details: Any = None) -> None:
        super().__init__(message, status_code=409, field=field, code="CONFLICT", details=details)


def validate_password_policy(password: str | None, field: str = "password") -> str:
    """Kiểm tra độ mạnh mật khẩu (>= 8 ký tự, chữ hoa, chữ thường, số, ký tự đặc biệt)."""
    if not password:
        raise ValidationError("Mật khẩu không được để trống.", field=field)
    if len(password) < 8:
        raise ValidationError("Mật khẩu phải có ít nhất 8 ký tự.", field=field)
    if not re.search(r"[A-Z]", password):
        raise ValidationError("Mật khẩu phải chứa ít nhất 1 chữ cái viết hoa (A-Z).", field=field)
    if not re.search(r"[a-z]", password):
        raise ValidationError("Mật khẩu phải chứa ít nhất 1 chữ cái viết thường (a-z).", field=field)
    if not re.search(r"[0-9]", password):
        raise ValidationError("Mật khẩu phải chứa ít nhất 1 chữ số (0-9).", field=field)
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValidationError("Mật khẩu phải chứa ít nhất 1 ký tự đặc biệt (ví dụ: @, #, $, !).", field=field)
    return password


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng PBKDF2-HMAC-SHA256 kèm salt ngẫu nhiên 16 byte (NFR-02)."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    if not plain_password or not stored_hash:
        return False
    try:
        parts = stored_hash.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
            return False
        iters = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
        computed = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_secret_key(), salt="bluemoon-ams-session")


def create_session_token(user_id: int, role: str, token_version: int = 1) -> str:
    """Tạo token phiên ký số gắn mã phiên duy nhất (jti) và phiên bản (ver) để thu hồi phía máy chủ."""
    return _serializer().dumps(
        {
            "uid": int(user_id),
            "role": role,
            "ver": int(token_version or 1),
            "jti": secrets.token_hex(16),
        }
    )


def verify_session_token(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    try:
        data = _serializer().loads(token, max_age=SESSION_MAX_AGE_SECONDS)
        if isinstance(data, dict) and "uid" in data:
            return data
        return None
    except (BadSignature, SignatureExpired):
        return None


def require_active_user(actor: dict[str, Any] | None) -> dict[str, Any]:
    if not actor:
        raise AuthError("Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.")
    if actor.get("status") != "ACTIVE":
        raise AuthError("Tài khoản hiện không ở trạng thái hoạt động.")
    return actor


def require_role(actor: dict[str, Any] | None, *allowed_roles: str) -> dict[str, Any]:
    user = require_active_user(actor)
    if user.get("role") not in allowed_roles:
        raise ForbiddenError("Bạn không có quyền truy cập hoặc thực hiện chức năng này.")
    return user
