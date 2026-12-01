"""Пароли, токены доступа и проверка сессий PetCare."""

from __future__ import annotations

import hashlib
import hmac
import secrets

ITERATIONS = 120_000
TOKEN_TTL_DAYS = 7


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS
    ).hex()
    return hmac.compare_digest(candidate, digest)


def new_session_token() -> str:
    """Создаёт непредсказуемый токен доступа для заголовка Authorization."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Хеширует токен: в базе хранится только хеш, не сам секрет."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
