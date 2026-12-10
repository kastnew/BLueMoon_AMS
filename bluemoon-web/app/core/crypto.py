"""Mã hóa dữ liệu nhạy cảm khi lưu trữ (Encryption at Rest - NFR-005, Nghị định 13/2023/NĐ-CP).

Sử dụng xác thực mã hóa đối xứng chuẩn thư viện Python (HMAC-SHA256 + CTR keystream SHA-256)
không phụ thuộc thư viện ngoài, tương thích mọi nền tảng.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from app.core.config import get_secret_key

ENC_PREFIX = "enc:v1:"


def _derive_keys(purpose: bytes) -> tuple[bytes, bytes]:
    master = get_secret_key().encode("utf-8")
    enc_key = hmac.new(master, b"enc:" + purpose, hashlib.sha256).digest()
    mac_key = hmac.new(master, b"mac:" + purpose, hashlib.sha256).digest()
    return enc_key, mac_key


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_field(value: str | None) -> str | None:
    """Mã hóa trường PII (CCCD, SĐT, Email) trước khi ghi xuống CSDL."""
    if value is None:
        return None
    s = str(value)
    if not s:
        return s
    if s.startswith(ENC_PREFIX):
        return s
    enc_key, mac_key = _derive_keys(b"pii")
    nonce = secrets.token_bytes(16)
    plain = s.encode("utf-8")
    stream = _keystream(enc_key, nonce, len(plain))
    cipher = bytes(a ^ b for a, b in zip(plain, stream))
    tag = hmac.new(mac_key, nonce + cipher, hashlib.sha256).digest()
    token = base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")
    return ENC_PREFIX + token


def decrypt_field(value: str | None) -> str | None:
    """Giải mã trường PII khi đọc từ CSDL; dữ liệu cũ chưa mã hóa được trả nguyên văn."""
    if value is None:
        return None
    s = str(value)
    if not s.startswith(ENC_PREFIX):
        return s
    try:
        raw = base64.urlsafe_b64decode(s[len(ENC_PREFIX):].encode("ascii"))
        if len(raw) < 48:
            return s
        nonce = raw[:16]
        tag = raw[16:48]
        cipher = raw[48:]
        enc_key, mac_key = _derive_keys(b"pii")
        expected_tag = hmac.new(mac_key, nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected_tag):
            return s
        stream = _keystream(enc_key, nonce, len(cipher))
        plain = bytes(a ^ b for a, b in zip(cipher, stream))
        return plain.decode("utf-8")
    except Exception:
        return s


def blind_index(value: str | None, namespace: str = "cccd") -> str | None:
    """Tạo chỉ mục băm HMAC xác định để kiểm tra trùng lặp / tra cứu chính xác mà không lưu plaintext."""
    if value is None:
        return None
    cleaned = str(value).strip().upper()
    if not cleaned:
        return None
    master = get_secret_key().encode("utf-8")
    return hmac.new(master, f"idx:{namespace}:{cleaned}".encode("utf-8"), hashlib.sha256).hexdigest()
