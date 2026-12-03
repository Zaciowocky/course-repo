"""密码与令牌的哈希工具。

只用标准库：不引入 passlib/bcrypt，避免 Windows + Python 3.14 装不上。
口令用 PBKDF2-HMAC-SHA256，令牌存哈希，明文只在响应里出现一次。
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

PBKDF2_ROUNDS = 120_000
TOKEN_BYTES = 32
INITIAL_PASSWORD_LENGTH = 8
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # 去掉了 i l o 0 1 这类易混字符


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """返回 (hash_hex, salt_hex)。"""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf8"), bytes.fromhex(salt), PBKDF2_ROUNDS)
    return digest.hex(), salt


def verify_password(password: str, password_hash: str, salt: str) -> bool:
    candidate, _ = hash_password(password, salt)
    return hmac.compare_digest(candidate, password_hash)


def hash_token(token: str) -> str:
    """令牌只存哈希：库被看到也拿不到可用令牌。"""
    return hashlib.sha256(token.encode("utf8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def new_initial_password(length: int = INITIAL_PASSWORD_LENGTH) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))
