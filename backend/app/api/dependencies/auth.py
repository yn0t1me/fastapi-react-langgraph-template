"""FastAPI dependencies for verified browser authentication boundaries."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, Request

from app.config import Settings
from app.core.auth import AccessTokenError, csrf_tokens_match, decode_access_token

ACCESS_COOKIE_NAME = "template_access_token"
CSRF_COOKIE_NAME = "template_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"


def get_current_identity(
    request: Request,
    access_token: Annotated[str | None, Cookie(alias=ACCESS_COOKIE_NAME)] = None,
) -> tuple[UUID, UUID]:
    """Return a verified access-token subject without accepting client owner IDs."""

    if access_token is None:
        raise _unauthenticated()
    settings: Settings = request.app.state.settings
    try:
        user_id, family_id = decode_access_token(access_token, settings=settings)
    except AccessTokenError as exception:
        raise _unauthenticated() from exception
    return user_id, family_id


def get_current_user(
    identity: Annotated[tuple[UUID, UUID], Depends(get_current_identity)],
) -> UUID:
    """Extract the authenticated user ID for owner-scoped resources."""

    return identity[0]


def require_csrf(
    request: Request,
    csrf_cookie: Annotated[str | None, Cookie(alias=CSRF_COOKIE_NAME)] = None,
) -> None:
    """Require the readable CSRF cookie to match the unsafe request header."""

    if not csrf_tokens_match(csrf_cookie, request.headers.get(CSRF_HEADER_NAME)):
        raise HTTPException(status_code=403, detail="Request failed.")


def _unauthenticated() -> HTTPException:
    return HTTPException(status_code=401, detail="Authentication is required.")
