# Directory Structure

## Scope / Trigger

The streaming chat feature crosses HTTP, service, graph, tool, configuration,
and error boundaries. Keep those concerns separate so a future provider or
persistence module does not leak into routes or the browser.

## Directory Layout

```text
backend/
  app/
    api/          # routers and HTTP/SSE serialization
    core/         # shared errors and logging
    graphs/       # LangGraph construction and model adapter
    schemas/      # Pydantic public contracts
    services/     # framework-independent use-case adapters
    tools/        # explicit, safe LangChain tools
    config.py     # typed settings and .env loading
    main.py       # FastAPI application factory
  tests/          # tests parallel the relevant app boundary
```

## Signatures

- Routes accept validated Pydantic input and depend on a service factory; see
  `app/api/routes/chat.py`.
- Services accept schemas and return typed domain events, not SSE strings; see
  `app/services/chat_service.py`.
- Graph builders accept an injectable model and return a runnable; see
  `app/graphs/chat_agent.py`.

## Contracts

- All public routes are mounted below `/api/v1`.
- `api` owns status codes, response headers, and SSE framing only.
- `services` maps schemas to LangChain messages and filters graph output into
  public events. It must not depend on FastAPI `Request` objects.
- `graphs` has no FastAPI dependency. Provider setup happens lazily after
  request validation, not during application import or health checks.
- Tools are explicit registrations and must be deterministic/read-only unless a
  later feature provides a reviewed permission boundary.

## Good / Base / Bad Cases

- Good: add a graph-specific transformation in `services/` and keep the route
  as a thin relay.
- Base: add a new public request or event model under `schemas/` and update its
  service and route tests together.
- Bad: invoke `ChatOpenAI`, read settings, or construct a graph directly in a
  route; this prevents isolated tests and couples HTTP to provider details.

## Tests Required

- Unit-test graph routing and service event adaptation with fake models/graphs.
- API-boundary-test route validation, SSE framing, and disconnect behavior.
- Do not require a provider key, live network, database, or global chat state.

## Wrong vs Correct

```python
# Wrong: HTTP code owns provider work.
@router.post("/chat/stream")
async def chat(request: ChatRequest):
    return ChatOpenAI(...).astream(request.messages)

# Correct: route delegates typed work to a service.
return StreamingResponse(stream_sse_events(stream_factory(chat_request), ...))
```
