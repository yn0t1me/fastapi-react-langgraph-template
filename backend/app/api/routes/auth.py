"""Cookie-authenticated account and device-session HTTP boundaries."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response

from app.api.dependencies.auth import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    get_current_identity,
    get_current_user,
    require_csrf,
)
from app.config import Settings
from app.core.auth import create_access_token, generate_csrf_token, is_trusted_origin
from app.db.repositories import SqlAlchemyAuthenticationRepository
from app.db.session import create_database_engine, create_session_factory
from app.schemas.auth import (
    AuthenticatedUserResponse,
    CredentialsRequest,
    DeviceSessionResponse,
)
from app.services.authentication_service import (
    AuthenticatedSession,
    AuthenticationError,
    AuthenticationService,
    DuplicateAccountError,
    SessionNotFoundError,
)

REFRESH_COOKIE_NAME = "template_refresh_token"
ACCESS_COOKIE_PATH = "/api/v1"
REFRESH_COOKIE_PATH = "/api/v1/auth/refresh"

router = APIRouter(prefix="/auth", tags=["auth"])


async def get_service(request: Request) -> AsyncIterator[AuthenticationService]:
    """Open a request-scoped transaction boundary for account operations."""

    settings: Settings = request.app.state.settings
    engine = create_database_engine(settings)
    session_factory = create_session_factory(engine)
    try:
        async with session_factory() as session:
            yield AuthenticationService(SqlAlchemyAuthenticationRepository(session))
    finally:
        await engine.dispose()


def require_trusted_origin(request: Request) -> None:
    """Reject auth entry points from origins not explicitly configured by operators."""

    settings: Settings = request.app.state.settings
    if not is_trusted_origin(request.headers.get("Origin"), settings=settings):
        raise HTTPException(status_code=403, detail="Request failed.")


@router.post("/register", response_model=AuthenticatedUserResponse, status_code=201)
async def register(
    body: CredentialsRequest,
    response: Response,
    request: Request,
    _origin: Annotated[None, Depends(require_trusted_origin)],
    service: Annotated[AuthenticationService, Depends(get_service)],
) -> object:
    """Create an account then immediately establish its first device session."""

    try:
        session = await service.register(
            email=body.email,
            password=body.password,
            user_agent=request.headers.get("User-Agent"),
        )
    except DuplicateAccountError as exception:
        raise HTTPException(
            status_code=400, detail="Unable to create this account."
        ) from exception
    _issue_cookies(response, session, request.app.state.settings)
    return session.user


@router.post("/login", response_model=AuthenticatedUserResponse)
async def login(
    body: CredentialsRequest,
    response: Response,
    request: Request,
    _origin: Annotated[None, Depends(require_trusted_origin)],
    service: Annotated[AuthenticationService, Depends(get_service)],
) -> object:
    """Verify generic local credentials and establish a new device session."""

    try:
        session = await service.login(
            email=body.email,
            password=body.password,
            user_agent=request.headers.get("User-Agent"),
        )
    except AuthenticationError as exception:
        raise HTTPException(status_code=401, detail="Unable to sign in.") from exception
    _issue_cookies(response, session, request.app.state.settings)
    return session.user


@router.post("/refresh", response_model=AuthenticatedUserResponse)
async def refresh(
    response: Response,
    request: Request,
    _origin: Annotated[None, Depends(require_trusted_origin)],
    service: Annotated[AuthenticationService, Depends(get_service)],
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
) -> object:
    """Consume one opaque refresh token exactly once and replace both credentials."""

    if refresh_token is None:
        _clear_cookies(response, request.app.state.settings)
        raise HTTPException(status_code=401, detail="Authentication is required.")
    try:
        session = await service.refresh(
            refresh_token, user_agent=request.headers.get("User-Agent")
        )
    except AuthenticationError as exception:
        _clear_cookies(response, request.app.state.settings)
        raise HTTPException(
            status_code=401, detail="Authentication is required."
        ) from exception
    _issue_cookies(response, session, request.app.state.settings)
    return session.user


@router.post("/logout", status_code=204)
async def logout(
    response: Response,
    request: Request,
    identity: Annotated[tuple[UUID, UUID], Depends(get_current_identity)],
    _csrf: Annotated[None, Depends(require_csrf)],
    service: Annotated[AuthenticationService, Depends(get_service)],
) -> None:
    await service.logout(*identity)
    _clear_cookies(response, request.app.state.settings)


@router.get("/me", response_model=AuthenticatedUserResponse)
async def me(
    user_id: Annotated[UUID, Depends(get_current_user)],
    service: Annotated[AuthenticationService, Depends(get_service)],
) -> object:
    # A valid token issued for a deleted account is treated as unauthenticated.
    user = await service.get_user(user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication is required.")
    return user


@router.get("/sessions", response_model=list[DeviceSessionResponse])
async def sessions(
    identity: Annotated[tuple[UUID, UUID], Depends(get_current_identity)],
    service: Annotated[AuthenticationService, Depends(get_service)],
) -> list[DeviceSessionResponse]:
    user_id, current_family_id = identity
    return [
        DeviceSessionResponse(
            family_id=session.family_id,
            user_agent=session.user_agent,
            created_at=session.created_at,
            last_used_at=session.last_used_at,
            idle_expires_at=session.idle_expires_at,
            absolute_expires_at=session.absolute_expires_at,
            is_current=session.family_id == current_family_id,
        )
        for session in await service.list_sessions(user_id, current_family_id)
    ]


@router.delete("/sessions/{family_id}", status_code=204)
async def revoke_session(
    family_id: UUID,
    identity: Annotated[tuple[UUID, UUID], Depends(get_current_identity)],
    _csrf: Annotated[None, Depends(require_csrf)],
    service: Annotated[AuthenticationService, Depends(get_service)],
) -> None:
    try:
        await service.revoke_other_session(*identity, family_id)
    except SessionNotFoundError as exception:
        raise HTTPException(
            status_code=404, detail="The requested resource was not found."
        ) from exception


@router.post("/sessions/revoke-others", status_code=204)
async def revoke_other_sessions(
    identity: Annotated[tuple[UUID, UUID], Depends(get_current_identity)],
    _csrf: Annotated[None, Depends(require_csrf)],
    service: Annotated[AuthenticationService, Depends(get_service)],
) -> None:
    await service.revoke_other_sessions(*identity)


def _issue_cookies(
    response: Response, session: AuthenticatedSession, settings: Settings
) -> None:
    response.set_cookie(
        ACCESS_COOKIE_NAME,
        create_access_token(
            user_id=session.user.id,
            family_id=session.refresh_session.family_id,
            settings=settings,
        ),
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path=ACCESS_COOKIE_PATH,
        max_age=15 * 60,
    )
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        session.token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
        max_age=int(
            (
                session.refresh_session.absolute_expires_at
                - session.refresh_session.created_at
            ).total_seconds()
        ),
    )
    response.set_cookie(
        CSRF_COOKIE_NAME,
        generate_csrf_token(),
        httponly=False,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )


def _clear_cookies(response: Response, settings: Settings) -> None:
    for name, path in (
        (ACCESS_COOKIE_NAME, ACCESS_COOKIE_PATH),
        (REFRESH_COOKIE_NAME, REFRESH_COOKIE_PATH),
        (CSRF_COOKIE_NAME, "/"),
    ):
        response.delete_cookie(
            name, path=path, secure=settings.auth_cookie_secure, samesite="lax"
        )
