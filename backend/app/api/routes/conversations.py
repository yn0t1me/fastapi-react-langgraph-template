"""Owner-scoped conversation HTTP and durable SSE boundaries."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.api.dependencies.auth import get_current_user, require_csrf
from app.api.routes.chat import stream_sse_events
from app.config import Settings
from app.core.observability import Observability
from app.db.checkpointer import open_checkpointer
from app.db.repositories import SqlAlchemyConversationRepository
from app.db.session import create_database_engine, create_session_factory
from app.graphs.chat_agent import (
    ToolBindableChatModel,
    build_chat_graph,
    create_chat_model,
)
from app.schemas.conversations import (
    ConversationChatRequest,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationResponse,
)
from app.services.chat_service import AsyncChatGraph
from app.services.conversation_service import (
    ConversationNotFoundError,
    ConversationService,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


async def get_service(request: Request) -> AsyncIterator[ConversationService]:
    settings: Settings = request.app.state.settings
    observability: Observability = request.app.state.observability
    engine = create_database_engine(settings)
    session_factory = create_session_factory(engine)
    try:
        async with session_factory() as session, open_checkpointer(settings) as saver:
            repository = SqlAlchemyConversationRepository(session)
            yield ConversationService(
                repository,
                saver,
                lambda active_saver: cast(
                    AsyncChatGraph,
                    build_chat_graph(
                        cast(ToolBindableChatModel, create_chat_model(settings)),
                        checkpointer=active_saver,
                    ),
                ),
                observability,
            )
    finally:
        await engine.dispose()


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=404, detail="The requested resource was not found."
    )


@router.post(
    "", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED
)
async def create_conversation(
    _body: ConversationCreateRequest,
    owner_id: Annotated[UUID, Depends(get_current_user)],
    _csrf: Annotated[None, Depends(require_csrf)],
    service: Annotated[ConversationService, Depends(get_service)],
) -> object:
    return await service.create(owner_id)


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(
    owner_id: Annotated[UUID, Depends(get_current_user)],
    service: Annotated[ConversationService, Depends(get_service)],
) -> object:
    return await service.list(owner_id)


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: UUID,
    owner_id: Annotated[UUID, Depends(get_current_user)],
    service: Annotated[ConversationService, Depends(get_service)],
) -> object:
    try:
        return await service.get(owner_id, conversation_id)
    except ConversationNotFoundError as exception:
        raise _not_found() from exception


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    owner_id: Annotated[UUID, Depends(get_current_user)],
    _csrf: Annotated[None, Depends(require_csrf)],
    service: Annotated[ConversationService, Depends(get_service)],
) -> None:
    try:
        await service.delete(owner_id, conversation_id)
    except ConversationNotFoundError as exception:
        raise _not_found() from exception


@router.post("/{conversation_id}/chat/stream")
async def stream_conversation_chat(
    conversation_id: UUID,
    chat_request: ConversationChatRequest,
    request: Request,
    owner_id: Annotated[UUID, Depends(get_current_user)],
    _csrf: Annotated[None, Depends(require_csrf)],
    service: Annotated[ConversationService, Depends(get_service)],
) -> StreamingResponse:
    try:
        await service.get(owner_id, conversation_id)
    except ConversationNotFoundError as exception:
        raise _not_found() from exception
    stream = service.stream_new_turn(owner_id, conversation_id, chat_request.content)
    return StreamingResponse(
        stream_sse_events(stream, request.is_disconnected),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{conversation_id}/resume/stream")
async def resume_conversation_chat(
    conversation_id: UUID,
    request: Request,
    owner_id: Annotated[UUID, Depends(get_current_user)],
    _csrf: Annotated[None, Depends(require_csrf)],
    service: Annotated[ConversationService, Depends(get_service)],
) -> StreamingResponse:
    try:
        conversation = await service.get(owner_id, conversation_id)
    except ConversationNotFoundError as exception:
        raise _not_found() from exception
    if not conversation.messages or conversation.messages[-1].status != "interrupted":
        raise _not_found()
    stream = service.stream_resume(owner_id, conversation_id)
    return StreamingResponse(
        stream_sse_events(stream, request.is_disconnected),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
