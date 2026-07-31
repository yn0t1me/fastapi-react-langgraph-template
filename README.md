# FastAPI + React + LangGraph Template

一个用于个人项目的全栈 AI 应用模板：React/Vite SPA 提供本地会话列表和
流式聊天体验，FastAPI 负责安全的 API 与 LangGraph 编排，PostgreSQL 保存会话
消息和 LangGraph durable checkpoint。后端和前端仍直接在宿主机终端启动；Docker
Compose 只管理本地 PostgreSQL，便于实时查看应用日志和热重载输出。

## 架构

```text
Browser (React + Vite)
  localStorage: local owner ID + active conversation ID
  GET/POST/DELETE conversation API + POST SSE stream
                    |
                    v
FastAPI
  owner-scoped route -> service -> SQLAlchemy repository
                       -> LangGraph + AsyncPostgresSaver
                    |
                    v
Docker Compose PostgreSQL
  Alembic application tables + LangGraph checkpoint tables
                    |
                    v
OpenAI-compatible provider
```

模型密钥、Provider URL、数据库 URL 和 LangGraph 实现只存在于后端。前端只调用
相对 `/api/...` 路径；开发时 Vite 将它代理到 FastAPI。浏览器的 local owner ID
只用于开发环境隔离，**不是认证或授权机制**；未来接入真实用户时，应替换 owner
ID 的解析边界，而保留 owner-scoped 的服务和仓储接口。

每个会话都拥有服务端创建的稳定 LangGraph `thread_id`。新消息只发送当前的一轮
用户输入，而不重发完整历史，避免 checkpoint reducer 重复累积消息。Agent 的图为
`model -> tools? -> model -> END`：模型返回工具调用时只会执行只读演示工具
`get_template_info`，随后回到模型决定结束或继续；图的递归上限是 `12`。

## 已包含与边界

已包含：

- FastAPI 健康检查、版本化 `/api/v1` API 和安全 JSON/SSE 错误。
- PostgreSQL 会话与消息持久化；会话列表可 New、切换、刷新恢复和永久 Delete。
- 流式 assistant 草稿状态：`streaming`、`complete`、`interrupted`；Stop、刷新或
  断连会保留已收到的文本并标记为 `interrupted`。
- LangGraph PostgreSQL checkpoint 与 Resume。Resume 从最新 durable graph state
  重新执行待处理工作，生成一条新的 assistant 消息；它不是从已中断 Provider HTTP
  token 的精确位置继续。
- OpenAI-compatible 模型配置、Python 标准库终端日志、可选轮转文件日志。
- 后端 Pytest/HTTPX（默认无数据库）以及单独的 PostgreSQL integration tests；前端
  Vitest/React Testing Library 测试。

尚未包含：真实认证/用户账户、生产部署与 CORS 配置、CI/CD、生产级迁移/备份策略、
Langfuse/LangSmith 或其他第三方观测、Playwright E2E 测试，以及有写入能力的 Agent
工具。

## 前置条件

- Python `3.12` 和 [uv](https://docs.astral.sh/uv)。
- Node.js `22` 或更高版本，以及 Corepack（用于固定的 `pnpm@9.12.0`）。
- Docker Compose 和本地 Docker daemon（只用于 PostgreSQL）。
- 一个支持 OpenAI-compatible Chat Completions API 的模型服务及 API Key；仅运行读、
  单元测试或前端测试时不需要 Key。

## 首次安装与配置

```bash
# 后端
cd backend
uv sync --all-groups
cp .env.example .env

# 前端
cd ../frontend
corepack enable
pnpm install --frozen-lockfile
```

### 配置后端 Provider 与 PostgreSQL

真实配置只保存在忽略的 `backend/.env`，不要提交。项目只读取 `TEMPLATE_` 前缀的
变量，因此操作系统中已有的 `OPENAI_API_KEY` 不会覆盖项目配置。不要改回旧的
`OPENAI_*` 或 `APP_LOG_*` 名称。

```dotenv
# OpenAI-compatible provider
TEMPLATE_OPENAI_API_KEY=replace-with-your-provider-key
# OpenAI 官方服务可留空；兼容服务填写 API 根地址。
TEMPLATE_OPENAI_BASE_URL=
TEMPLATE_OPENAI_MODEL=gpt-4.1-mini

# SQLAlchemy async engine / LangGraph psycopg checkpointer 分别使用各自 URL。
TEMPLATE_POSTGRES_URL=postgresql+asyncpg://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/fastapi_langgraph
TEMPLATE_CHECKPOINT_POSTGRES_URL=postgresql://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/fastapi_langgraph

# 终端日志始终启用；文件为空时不写文件。
TEMPLATE_APP_LOG_LEVEL=INFO
TEMPLATE_APP_LOG_FILE=
TEMPLATE_APP_LOG_MESSAGE_PREVIEWS=false
```

智谱 GLM 等兼容服务可使用相同变量，例如：

```dotenv
TEMPLATE_OPENAI_API_KEY=replace-with-your-glm-api-key
TEMPLATE_OPENAI_BASE_URL=https://open.bigmodel.cn/api/paas/v4/
TEMPLATE_OPENAI_MODEL=glm-4-flash
```

API Key 只填写原始值，不要加 `Bearer `、`Authorization:`、引号或额外空格。
`TEMPLATE_APP_LOG_FILE=logs/backend.log` 可启用轮转文件日志（5 MiB、保留 3 个
备份）；日志不应包含 API Key、Authorization、完整请求、完整对话或 Provider 原始响应。
前端 `frontend/.env` 可选且只允许公开变量，例如
`VITE_API_BASE_URL=http://127.0.0.1:8000`；绝不能把模型或数据库凭据放进 `VITE_*`。

## 本地启动

应用按以下顺序启动。迁移和 checkpoint 表初始化是**显式、幂等的开发操作**；
FastAPI 启动从不自动修改数据库 schema。

```bash
# 终端 1：仓库根目录，只启动数据库基础设施
docker compose up -d postgres

# 终端 2：后端（首次启动和 schema 变更后执行前两条）
cd backend
uv run alembic upgrade head
uv run python -m app.db.checkpoint_setup
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 终端 3：前端
cd frontend
pnpm run dev
```

Compose 使用 `postgres:16-alpine`，并只绑定 `127.0.0.1:5432`。Vite 通常显示
`http://localhost:5173/`，其 `/api` proxy 转发到 `VITE_API_BASE_URL`，因此本地开发
无需额外 CORS。若服务运行在 WSL/Linux 而 Windows 的 localhost 转发不可用，可使用
Vite 打印的 Network 地址，或执行 `pnpm run dev -- --host 0.0.0.0`。

```bash
curl http://127.0.0.1:8000/api/v1/health
# {"status":"ok"}
```

交互式 API 文档在 `http://127.0.0.1:8000/docs`。修改 `.env` 后请完全重启 Uvicorn；
reload 不保证重新读取环境文件。

### 本地数据库边界

`alembic upgrade head` 只管理应用的 `conversations` / `messages` 表；
`python -m app.db.checkpoint_setup` 只管理 LangGraph 的 checkpoint 表。两个命令都
必须在配置了相应 URL 的情况下运行。普通 API 读取不会需要 Provider Key，但创建流或
Resume 时需要有效的模型配置。

如需丢弃**此项目的全部本地 PostgreSQL 数据**（会永久删除会话、消息和 checkpoints），
在仓库根目录显式执行：

```bash
docker compose down -v
```

该命令会移除 Compose 的 `postgres_data` volume，无法恢复；它不是日常启动、测试或
迁移步骤的一部分。之后重新 `up`、迁移并初始化 checkpoint 表即可得到空库。

## 会话 API 与 SSE 契约

主要 API 是 owner-scoped conversation API。所有请求都需要 UUID 格式的
`X-Local-Owner-Id` header；缺失或格式错误会得到安全的 HTTP `422`，不存在或不属于
该 owner 的会话统一得到安全的 `404`。这避免暴露会话是否属于其他本地浏览器。

| 方法 | 路径 | 含义 |
| --- | --- | --- |
| `POST` | `/api/v1/conversations` | 创建标题为 `New conversation` 的会话。 |
| `GET` | `/api/v1/conversations` | 按最近更新时间列出当前 owner 的会话。 |
| `GET` | `/api/v1/conversations/{id}` | 读取会话和确定顺序的消息历史。 |
| `DELETE` | `/api/v1/conversations/{id}` | 永久删除会话、消息及该 thread 的 checkpoints。 |
| `POST` | `/api/v1/conversations/{id}/chat/stream` | 保存一条新 user 输入并流式生成 assistant 草稿。 |
| `POST` | `/api/v1/conversations/{id}/resume/stream` | 从最新 checkpoint 恢复最新的 interrupted 工作。 |

创建请求体为 `{}`。聊天请求只传一条新内容，最大 8,000 字符：

```json
{"content":"请介绍这个模板；必要时调用工具。"}
```

首条 user 消息持久化后会将标题更新为该内容经空白规范化后的前 60 个字符。删除是永久
操作，前端必须确认；不会提供恢复窗口。`resume/stream` 仅在会话最后一条消息是
`interrupted` 的 assistant 消息时有效，并会新增 assistant 消息而不改写原消息。

两个流端点以 SSE 返回以下公开事件：

```text
event: token
data: {"text":"..."}

event: error
data: {"code":"chat_stream_failed","message":"Unable to generate a response right now."}

event: done
data: {}
```

成功流产生零或多个 `token` 后恰好一个 `done`。流开始后的失败产生 `error`，**不会**
再附加 `done`。浏览器 Stop、刷新或连接断开也不会产生额外 SSE 帧，但后端会关闭生成器，
将当前草稿的已接收文本持久化为 `interrupted`。流中的文本每 256 字符或 0.5 秒批量刷新；
故障最多可能丢失当前未刷新的尾部。

旧的 `POST /api/v1/chat/stream` 仍为过渡性 stateless 示例端点；它不保存会话也不使用
checkpoint。新前端及新增集成应使用上表的 conversation API，不要在同一会话中把完整历史
重发给持久化端点。

## 质量检查

普通后端测试使用 fake，不需要 Docker PostgreSQL、模型 Key 或外部 Provider：

```bash
cd backend
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
```

真实 PostgreSQL integration tests 需要先启动数据库、运行 Alembic 和 checkpoint
bootstrap；覆盖 durable checkpoint、独立 saver 重连和 thread 删除：

```bash
cd backend
uv run pytest -o addopts="" -m integration
```

前端：

```bash
cd frontend
pnpm format:check
pnpm lint
pnpm typecheck
pnpm run test --run
pnpm build
```

注意使用 `pnpm run test --run`，不要使用 `pnpm test --run`，后者可能被 pnpm 当作自身
参数解析。

## 排查

- **`provider_configuration_error` 或 `chat_stream_failed`**：检查 `backend/.env` 中
  `TEMPLATE_OPENAI_API_KEY`、Base URL、模型名、账户权限与工具调用能力；后端终端含诊断
  日志，浏览器只显示安全错误。
- **系统已有 `OPENAI_API_KEY`**：无需删除它。确认 `.env` 使用的是
  `TEMPLATE_OPENAI_API_KEY`，随后完全重启后端。
- **会话 API 返回 422/404**：确认每次请求都带有效 UUID 的 `X-Local-Owner-Id`；不同
  浏览器/存储空间的 owner ID 互相不可见。
- **消息一直显示 `streaming`**：更新到当前代码并重启后端；SSE relay 会在 Stop、刷新或
  断连时关闭内部生成器，以便将草稿改为 `interrupted`。使用足够长的模型输出测试 Stop。
- **编辑器显示 `react/jsx-runtime` 不存在**：在 `frontend/` 运行
  `pnpm install --frozen-lockfile`，并让编辑器使用工作区 TypeScript（必要时重启 TS Server）。
