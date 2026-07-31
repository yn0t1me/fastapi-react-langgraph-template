from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.config import Settings
from app.core.auth import (
    ACCESS_TOKEN_LIFETIME,
    AccessTokenError,
    AuthenticationConfigurationError,
    PasswordValidationError,
    create_access_token,
    csrf_tokens_match,
    decode_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_password,
    is_trusted_origin,
    normalize_email,
    token_digest,
    validate_auth_settings,
    validate_password,
    verify_password,
)


def auth_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "auth_jwt_secret": "a" * 32,
        "auth_trusted_origins": ("https://app.example.test",),
    }
    defaults.update(overrides)
    return Settings(_env_file=None, **defaults)


def test_normalize_email_trims_and_lowercases() -> None:
    assert normalize_email("  PERSON@Example.TEST ") == "person@example.test"


@pytest.mark.parametrize("password", ["short", "a" * 129])
def test_password_length_policy_rejects_invalid_values(password: str) -> None:
    with pytest.raises(PasswordValidationError):
        validate_password(password)


def test_argon2id_hashes_and_verifies_password_without_plaintext() -> None:
    password = "correct-horse-battery-staple"

    password_hash = hash_password(password)

    assert password not in password_hash
    assert password_hash.startswith("$argon2id$")
    assert verify_password(password_hash, password) is True
    assert verify_password(password_hash, "not-the-password") is False
    assert verify_password("not-an-argon2-hash", password) is False


def test_access_token_round_trip_contains_only_verified_identity_claims() -> None:
    settings = auth_settings()
    user_id = uuid4()
    family_id = uuid4()
    now = datetime.now(UTC)

    token = create_access_token(
        user_id=user_id, family_id=family_id, settings=settings, now=now
    )

    assert decode_access_token(token, settings=settings) == (user_id, family_id)
    assert ACCESS_TOKEN_LIFETIME == timedelta(minutes=15)


def test_access_token_rejects_tampering() -> None:
    settings = auth_settings()
    token = create_access_token(user_id=uuid4(), family_id=uuid4(), settings=settings)

    with pytest.raises(AccessTokenError):
        decode_access_token(f"{token}tampered", settings=settings)


def test_access_token_rejects_expired_tokens() -> None:
    settings = auth_settings()
    token = create_access_token(
        user_id=uuid4(),
        family_id=uuid4(),
        settings=settings,
        now=datetime.now(UTC) - ACCESS_TOKEN_LIFETIME - timedelta(seconds=1),
    )

    with pytest.raises(AccessTokenError):
        decode_access_token(token, settings=settings)


def test_auth_configuration_requires_secret_and_secure_production_cookies() -> None:
    with pytest.raises(AuthenticationConfigurationError, match="JWT_SECRET"):
        validate_auth_settings(Settings(_env_file=None))

    with pytest.raises(AuthenticationConfigurationError, match="COOKIE_SECURE"):
        validate_auth_settings(
            auth_settings(app_environment="production", auth_cookie_secure=False)
        )

    with pytest.raises(AuthenticationConfigurationError, match="TRUSTED_ORIGINS"):
        validate_auth_settings(auth_settings(auth_trusted_origins=()))

    validate_auth_settings(
        auth_settings(app_environment="production", auth_cookie_secure=True)
    )


def test_refresh_and_csrf_values_are_random_and_only_digest_persists() -> None:
    first_refresh = generate_refresh_token()
    second_refresh = generate_refresh_token()
    csrf_token = generate_csrf_token()

    assert first_refresh != second_refresh
    assert first_refresh not in token_digest(first_refresh)
    assert len(token_digest(first_refresh)) == 64
    assert csrf_token


def test_csrf_tokens_require_present_constant_time_equal_values() -> None:
    assert csrf_tokens_match("csrf-value", "csrf-value") is True
    assert csrf_tokens_match("csrf-value", "another-value") is False
    assert csrf_tokens_match(None, "csrf-value") is False
    assert csrf_tokens_match("csrf-value", None) is False
    assert csrf_tokens_match("", "") is False


def test_origin_allowlist_requires_an_exact_absolute_origin() -> None:
    settings = auth_settings()

    assert is_trusted_origin("https://APP.example.test", settings=settings) is True
    assert is_trusted_origin("https://app.example.test/", settings=settings) is False
    assert (
        is_trusted_origin("https://attacker.example.test", settings=settings) is False
    )
    assert is_trusted_origin(None, settings=settings) is False
