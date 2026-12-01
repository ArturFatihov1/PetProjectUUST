"""Хеширование и проверка паролей без сторонних криптографических пакетов."""

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 120_000
SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Возвращает строку вида pbkdf2_sha256$итерации$соль$хеш."""
    salt = secrets.token_hex(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        ITERATIONS,
    )
    return f"{ALGORITHM}${ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Сравнивает пароль с сохранённым хешем за постоянное время."""
    try:
        algorithm, iterations, salt, digest = encoded.split("$", 3)
    except (AttributeError, ValueError):
        return False
    if algorithm != ALGORITHM:
        return False
    try:
        expected = bytes.fromhex(digest)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            int(iterations),
        )
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)
