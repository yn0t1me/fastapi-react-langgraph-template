"""Pure security primitives shared by the later authentication boundaries."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import UUID

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.config import Settings

ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
MINIMUM_PASSWORD_LENGTH = 12
MAXIMUM_PASSWORD_LENGTH = 128
MINIMUM_JWT_SECRET_LENGTH = 32

_PASSWORD_HASHER = PasswordHasher(type=Type.ID)


class AuthenticationConfigurationError(ValueError):
    """Raised when required authentication security configuration is unsafe."""


class AccessTokenError(ValueError):
    """Raised when an access token cannot establish an authenticated identity."""


class PasswordValidationError(ValueError):
    """Raised when a password fails the account password policy."""


def validate_auth_settings(settings: Settings) -> None:
    """Reject missing signing material and insecure production cookie settings."""

    secret = _jwt_secret(settings)
    if len(secret) < MINIMUM_JWT_SECRET_LENGTH:
        msg = "TEMPLATE_AUTH_JWT_SECRET must contain at least 32 characters."
        raise AuthenticationConfigurationError(msg)
    if settings.app_environment == "production" and not settings.auth_cookie_secure:
        msg = "TEMPLATE_AUTH_COOKIE_SECURE must be true in production."
        raise AuthenticationConfigurationError(msg)
    if not settings.auth_trusted_origins:
        msg = "TEMPLATE_AUTH_TRUSTED_ORIGINS must configure at least one origin."
        raise AuthenticationConfigurationError(msg)
    for origin in settings.auth_trusted_origins:
        _normalize_origin(origin)


def normalize_email(email: str) -> str:
    """Return the canonical email representation used for identity uniqueness."""

    return email.strip().lower()


def validate_password(password: str) -> None:
    """Enforce the deliberately simple length-only password policy."""

    if not MINIMUM_PASSWORD_LENGTH <= len(password) <= MAXIMUM_PASSWORD_LENGTH:
        msg = (
            f"Password must be between {MINIMUM_PASSWORD_LENGTH} and "
            f"{MAXIMUM_PASSWORD_LENGTH} characters."
        )
        raise PasswordValidationError(msg)


def hash_password(password: str) -> str:
    """Hash a validated password using Argon2id and a fresh random salt."""

    validate_password(password)
    return _PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify credentials without exposing which password operation failed."""

    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (InvalidHashError, VerificationError, VerifyMismatchError):
        return False


def create_access_token(
    *,
    user_id: UUID,
    family_id: UUID,
    settings: Settings,
    now: datetime | None = None,
) -> str:
    """Create a short-lived JWT containing only verified identity identifiers."""

    validate_auth_settings(settings)
    issued_at = _utc_now(now)
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(family_id),
            "iat": issued_at,
            "exp": issued_at + ACCESS_TOKEN_LIFETIME,
        },
        _jwt_secret(settings),
        algorithm="HS256",
    )


def decode_access_token(token: str, *, settings: Settings) -> tuple[UUID, UUID]:
    """Verify a token and return its user and refresh-family identifiers."""

    validate_auth_settings(settings)
    try:
        payload = jwt.decode(
            token,
            _jwt_secret(settings),
            algorithms=["HS256"],
            options={"require": ["sub", "sid", "iat", "exp"]},
        )
        return UUID(payload["sub"]), UUID(payload["sid"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exception:
        raise AccessTokenError("The access token is invalid.") from exception


def generate_refresh_token() -> str:
    """Generate an opaque 256-bit refresh secret for one persisted token row."""

    return token_urlsafe(32)


def token_digest(token: str) -> str:
    """Return the database-safe SHA-256 digest of an opaque secret."""

    return sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a non-identity random value for double-submit CSRF checks."""

    return token_urlsafe(32)


def csrf_tokens_match(cookie_token: str | None, header_token: str | None) -> bool:
    """Compare present CSRF values in constant time."""

    return (
        isinstance(cookie_token, str)
        and bool(cookie_token)
        and isinstance(header_token, str)
        and bool(header_token)
        and compare_digest(cookie_token, header_token)
    )


def is_trusted_origin(origin: str | None, *, settings: Settings) -> bool:
    """Return whether an Origin header exactly matches the configured allowlist."""

    if origin is None:
        return False
    try:
        normalized_origin = _normalize_origin(origin)
        return any(
            compare_digest(normalized_origin, _normalize_origin(allowed_origin))
            for allowed_origin in settings.auth_trusted_origins
        )
    except ValueError:
        return False


def _jwt_secret(settings: Settings) -> str:
    if settings.auth_jwt_secret is None:
        msg = "TEMPLATE_AUTH_JWT_SECRET must be configured."
        raise AuthenticationConfigurationError(msg)
    return settings.auth_jwt_secret.get_secret_value()


def _utc_now(value: datetime | None) -> datetime:
    current_time = value if value is not None else datetime.now(UTC)
    return current_time.astimezone(UTC)


def _normalize_origin(origin: str) -> str:
    parsed = urlsplit(origin)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or parsed.path
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        msg = "Authentication trusted origins must be absolute origins."
        raise ValueError(msg)
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
