# Error Handling

## Scenario: Owner-Scoped HTTP and Durable Streaming Failures

### 1. Scope / Trigger

Conversation CRUD and streaming cross validation, owner isolation, committed
SSE headers, persistence and provider failures. Clients need stable safe errors
without database details, provider payloads, traces or secrets.

### 2. Signatures

- `GET /api/v1/health`
- `POST|GET /api/v1/conversations`
- `GET|DELETE /api/v1/conversations/{conversation_id}`
- `POST /api/v1/conversations/{conversation_id}/chat/stream`
- `POST /api/v1/conversations/{conversation_id}/resume/stream`
- Safe JSON/SSE error: `{"code": string, "message": string}`

### 3. Contracts

- Invalid request data before streaming returns safe HTTP `422` JSON. Missing
  or malformed client fields must not leak Pydantic/FastAPI detail.
- Unknown and foreign conversations both return the same safe HTTP `404` JSON.
- Missing/invalid access cookie returns safe HTTP `401`. Invalid CSRF token or
  untrusted registration/login/refresh Origin returns safe HTTP `403`.
- Missing provider configuration after stream start emits SSE `error` with
  `provider_configuration_error`; any graph/provider persistence failure emits
  `chat_stream_failed`. Neither gets a trailing `done`.
- Success emits zero or more `token` events then exactly one `done` with `{}`.
- On disconnect/cancellation, emit no synthetic error/done. Close the source
  async generator so its `finally` persists the draft as `interrupted`.

### 4. Validation & Error Matrix

| Condition | Transport | Public result |
| --- | --- | --- |
| Invalid body or owner UUID | HTTP 422 JSON | Safe `http_error` envelope |
| Unknown / foreign conversation | HTTP 404 JSON | Safe `http_error` envelope |
| Missing/invalid access cookie | HTTP 401 JSON | Safe `http_error` envelope |
| Missing/mismatched CSRF or untrusted Origin | HTTP 403 JSON | Safe `http_error` envelope |
| No API key at graph construction | SSE | `provider_configuration_error` |
| Provider/graph failure after headers | SSE | `chat_stream_failed`, no `done` |
| Browser Stop, refresh, disconnect | No extra frame | Draft persisted `interrupted` |
| Resume when final message is not interrupted | HTTP 404 JSON | Safe not-found behavior |

### 5. Good / Base / Bad Cases

- Good: log original exception server-side, preserve flushed draft text, and
  send fixed client-safe SSE error.
- Base: map a foreign conversation to the same not-found response as an absent
  one, and let the frontend refresh persisted state after a stream ends.
- Bad: expose `str(exception)`, raw validation detail/provider JSON, or return
  from the SSE relay on disconnect without closing the nested generator.

### 6. Tests Required

- Assert missing/invalid auth cookie, CSRF and Origin failures receive safe JSON.
- Assert foreign IDs are indistinguishable from absent IDs for verified users.
- Assert SSE success ends once, an SSE error has no trailing done, and
  disconnect closes a conversation stream / changes its draft to interrupted.

### 7. Wrong vs Correct

```python
# Wrong: returns without letting the conversation generator finalize its draft.
if await is_disconnected():
    return

# Correct: always close async-generator streams in the SSE relay finally block.
finally:
    if isinstance(stream, AsyncGenerator):
        await stream.aclose()
```
