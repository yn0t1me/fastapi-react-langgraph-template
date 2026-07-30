# Error Handling

## Scenario: Public HTTP and Streaming Failures

### 1. Scope / Trigger

Chat streaming crosses the point where HTTP headers become committed. Clients
need one safe, stable error shape before and during a stream without provider
internals, stack traces, or secrets.

### 2. Signatures

- `GET /api/v1/health`
- `POST /api/v1/chat/stream`
- JSON/SSE error payload: `{"code": string, "message": string}`

### 3. Contracts

- Pydantic/FastAPI validation before streaming returns HTTP `422` JSON with
  `code="validation_error"` and `message="The request is invalid."`.
- Unknown routes return HTTP `404` JSON with `code="not_found"`.
- A missing provider configuration during graph creation emits SSE `error`
  with `code="provider_configuration_error"`.
- A failure after stream start emits SSE `error` with
  `code="chat_stream_failed"`; it does not emit `done` afterward.
- A successful stream emits zero or more `token` events and exactly one final
  `done` event with `{}`.

### 4. Validation & Error Matrix

| Condition | Transport | Public response |
|---|---|---|
| Invalid request shape/content | HTTP 422 JSON | `validation_error` |
| Route absent | HTTP 404 JSON | `not_found` |
| No API key when graph requested | SSE | `provider_configuration_error` |
| Provider/graph failure after headers | SSE | `chat_stream_failed` |
| Browser disconnect/cancellation | no extra frame | cancellation propagates |

### 5. Good / Base / Bad Cases

- Good: log the original exception server-side and return a fixed client-safe
  message.
- Base: translate known configuration failures separately from generic graph
  failures.
- Bad: serialize `str(exception)`, validation details, raw provider JSON, or a
  traceback to JSON/SSE.

### 6. Tests Required

- Assert invalid input gets the exact safe JSON envelope.
- Assert SSE encoding, success `done`, and a stream error without trailing
  `done`.
- Assert cancelled streams re-raise `asyncio.CancelledError` rather than turn
  into an error event.

### 7. Wrong vs Correct

```python
# Wrong
yield {"error": str(exception)}

# Correct
yield ErrorEventPayload(
    code="chat_stream_failed",
    message="Unable to generate a response right now.",
)
```
