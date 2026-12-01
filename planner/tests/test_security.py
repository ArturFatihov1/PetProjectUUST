"""Модульные проверки хеширования и сравнения паролей."""

from core.security import ALGORITHM, ITERATIONS, hash_password, verify_password


def test_hash_has_expected_format() -> None:
    encoded = hash_password("strong!!!")

    algorithm, iterations, salt, digest = encoded.split("$", 3)

    assert algorithm == ALGORITHM
    assert int(iterations) == ITERATIONS
    assert len(salt) == 32
    assert len(digest) == 64


def test_open_password_is_not_stored_in_hash() -> None:
    encoded = hash_password("strong!!!")

    assert "strong!!!" not in encoded


def test_same_password_gives_different_hashes() -> None:
    first = hash_password("strong!!!")
    second = hash_password("strong!!!")

    assert first != second


def test_verify_accepts_correct_password() -> None:
    encoded = hash_password("strong!!!")

    assert verify_password("strong!!!", encoded) is True


def test_verify_rejects_wrong_password() -> None:
    encoded = hash_password("strong!!!")

    assert verify_password("Strong!!!", encoded) is False
    assert verify_password("", encoded) is False


def test_verify_rejects_broken_hash() -> None:
    assert verify_password("strong!!!", "not-a-hash") is False
    assert verify_password("strong!!!", "") is False
    assert verify_password("strong!!!", "md5$1$00$00") is False
    assert verify_password("strong!!!", "pbkdf2_sha256$abc$00$00") is False
    assert verify_password("strong!!!", "pbkdf2_sha256$120000$00$zz") is False
