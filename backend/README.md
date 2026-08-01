# Backend

FastAPI、SQLAlchemy async persistence 和 LangGraph 后端。仓库级架构、前端启动、
完整 API/SSE 契约及 GLM/OpenAI-compatible 排查在根目录 [README.md](../README.md)。

## 快速开始

需要 Python 3.12、`uv` 和从仓库根目录可用的 Docker Compose：

```bash
uv sync --all-groups
cp .env.example .env

# 从仓库根目录启动 PostgreSQL；不会启动或容器化 FastAPI/Vite。
docker compose up -d postgres

# 在 backend/ 中显式准备两个独立 schema 边界。
uv run alembic upgrade head
uv run python -m app.db.checkpoint_setup
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`alembic upgrade head` 管理应用表，`checkpoint_setup` 管理 LangGraph checkpoint 表。
FastAPI 启动不会自动执行其中任何一个操作；未迁移或未初始化是应由本地开发者显式处理的
可见配置问题。

`.env` 使用项目专属变量，避免系统通用 `OPENAI_*` 环境变量覆盖项目：

```dotenv
TEMPLATE_OPENAI_API_KEY=replace-with-your-provider-key
TEMPLATE_OPENAI_BASE_URL=
TEMPLATE_OPENAI_MODEL=gpt-4.1-mini

# SQLAlchemy requires asyncpg; AsyncPostgresSaver requires psycopg URL syntax.
TEMPLATE_POSTGRES_URL=postgresql+asyncpg://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/fastapi_langgraph
TEMPLATE_CHECKPOINT_POSTGRES_URL=postgresql://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/fastapi_langgraph

TEMPLATE_APP_LOG_LEVEL=INFO
TEMPLATE_APP_LOG_FILE=
TEMPLATE_APP_LOG_MESSAGE_PREVIEWS=false

# Optional Langfuse Cloud tracing. Store real values only in ignored .env or a
# deployment secret manager; incomplete or unreachable tracing is a no-op.
TEMPLATE_LANGFUSE_ENABLED=false
TEMPLATE_LANGFUSE_PUBLIC_KEY=
TEMPLATE_LANGFUSE_SECRET_KEY=
TEMPLATE_LANGFUSE_HOST=
TEMPLATE_LANGFUSE_CAPTURE_CONTENT=false
TEMPLATE_OBSERVABILITY_HMAC_SECRET=

TEMPLATE_APP_ENVIRONMENT=development
TEMPLATE_AUTH_JWT_SECRET=replace-with-a-long-random-secret
TEMPLATE_AUTH_COOKIE_SECURE=false
TEMPLATE_AUTH_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Provider key、数据库 URL 和日志文件都不能提交或传给浏览器。`TEMPLATE_APP_LOG_FILE`
留空时只写终端；设为相对路径时使用 5 MiB / 3 backups 的轮转文件。

认证 secret 至少 32 字符。`AUTH_TRUSTED_ORIGINS` 是注册、登录和 refresh 的精确
Origin allowlist；当前浏览器/Vite 地址不在其中会得到安全 `403`。开发 HTTP 明确使用
`AUTH_COOKIE_SECURE=false`；production 必须设 `APP_ENVIRONMENT=production`、HTTPS
和 `AUTH_COOKIE_SECURE=true`，否则 `create_app` 拒绝启动。

## Langfuse Cloud Observability

Langfuse is optional best-effort diagnostics for authenticated durable
conversation Chat and Resume only. PostgreSQL conversation/message rows and
LangGraph checkpoints remain the recovery source of truth; the legacy stateless
`/api/v1/chat/stream` example is not instrumented.

Enable export with `TEMPLATE_LANGFUSE_ENABLED=true` plus Cloud public/secret
keys and `TEMPLATE_OBSERVABILITY_HMAC_SECRET`, all backend-only secrets. The
HMAC secret generates a stable pseudonymous user ID; traces use server-owned
`thread_id` as session and include safe conversation/execution/model/environment
and correlation metadata. Email and raw internal user UUID never leave backend.

Development content capture requires explicit opt-in:

```dotenv
TEMPLATE_APP_ENVIRONMENT=development
TEMPLATE_LANGFUSE_ENABLED=true
TEMPLATE_LANGFUSE_CAPTURE_CONTENT=true
```

This sends model/tool inputs and outputs to the Cloud project. Production always
redacts callback payloads, even if capture is requested. Neither mode sends
cookies, JWTs, CSRF tokens, passwords, provider keys, request headers or raw
provider responses. Disable export with `TEMPLATE_LANGFUSE_ENABLED=false`;
disabled, incomplete or failed tracing cannot change SSE, persistence,
cancellation or safe errors.

## Conversation API

认证 API 位于 `/api/v1/auth`：register、login、refresh、logout、me、sessions、撤销
单设备和 revoke-others。access/refresh token 只在 HttpOnly cookie 中；refresh session
在 PostgreSQL 中以 digest、family、rotation/revocation metadata 保存。客户端绝不接收
token、digest 或 password hash。

主会话 API 位于 `/api/v1/conversations`，由 access JWT 的 verified user UUID 授权；
不再接受 `X-Local-Owner-Id`。会话 ID 不能单独授权读取、写入、Resume 或 Delete：未知
或非当前用户的会话统一返回安全 `404`。

- `POST /conversations`、`GET /conversations`、`GET /conversations/{id}`、
  `DELETE /conversations/{id}` 提供 CRUD/history；Delete 永久移除应用行和 LangGraph
  `thread_id` checkpoint。
- `POST /conversations/{id}/chat/stream` 接收 `{ "content": "one new turn" }`，立即
  持久化 user 行和 `assistant/streaming` draft。不要提交完整浏览器历史。
- `POST /conversations/{id}/resume/stream` 仅恢复最后一条 `interrupted` assistant 后的
  latest durable checkpoint，并新建 assistant draft；它不能精确续接已中断的 Provider token。

认证后的所有 unsafe 请求（包括会话创建/删除/stream、logout 和设备撤销）必须使用
双提交 `X-CSRF-Token`；它与可读 CSRF cookie 常量时间匹配。流沿用 `token`、`error`、`done` SSE 事件。成功以一个 `done` 结束；流中失败只发送安全
`error`，没有 trailing `done`。断连、刷新或取消关闭异步生成器，使草稿状态持久化为
`interrupted`。

旧 `/api/v1/chat/stream` 是未持久化兼容示例，不是新前端的主路径。

## Tests

```bash
# Database-free checks
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest

# Requires a healthy Docker PostgreSQL plus the explicit setup commands above.
uv run pytest -o addopts="" -m integration
```

如需清空本项目的本地 PostgreSQL 数据，只能从仓库根目录明确执行
`docker compose down -v`。这会永久移除 `postgres_data` volume（包括会话、消息和
checkpoint），不是普通测试或启动命令。
