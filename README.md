# FastAPI + React + LangGraph Template

一个用于个人项目的全栈 AI 应用模板。它提供一个运行在浏览器内存中的多轮聊天界面、一个 FastAPI 流式 API，以及带安全本地工具示例的 LangGraph Agent。

## 架构

```text
Browser
  React + Vite + TypeScript
  - 浏览器内存中的消息历史
  - fetch + ReadableStream 读取 SSE
              |
              | POST /api/v1/chat/stream
              v
FastAPI
  - 请求校验和 SSE 帧编码
  - Chat service（安全错误与取消处理）
  - LangGraph: model -> tools? -> model -> END
              |
              v
OpenAI-compatible provider
  - OpenAI 或兼容服务（例如智谱 GLM）
```

模型密钥、Provider URL 和 LangGraph 实现只存在于后端。前端只请求相对路径 `/api/...`，开发时由 Vite 代理到 FastAPI。每次发送会带上当前页面中已完成的完整消息历史；刷新页面会清空会话，不使用数据库或 checkpoint。

Agent 在模型返回工具调用时，会执行唯一的只读本地演示工具 `get_template_info`，再回到模型继续判断是否结束或继续调用工具。该工具不读取文件、不访问网络、不执行命令，也不会写入任何数据。图执行设置了 `12` 次递归上限，防止异常工具循环。

## 首个里程碑范围

已包含：

- FastAPI 健康检查和版本化 `/api/v1` API。
- 多轮、纯内存聊天；输入框支持 Enter 发送、Shift+Enter 换行、Stop 中止。
- `token`、`error`、`done` SSE 事件；前端会逐个追加接收到的文本事件。
- OpenAI-compatible 模型配置和安全的本地工具调用示例。
- Python 标准库终端日志，以及可选的轮转文件日志。
- 后端 Pytest/HTTPX 与前端 Vitest/React Testing Library 测试。

尚未包含：认证、用户/会话持久化、PostgreSQL、LangGraph durable checkpoint、Docker Compose、生产部署与 CORS 配置、CI/CD、Langfuse/LangSmith 或其他第三方可观测性、Playwright E2E 测试。这些应在后续独立模块中加入，而不是假定已经存在。

> PostgreSQL persistence and durable checkpoints are currently being added on
> the `feature/postgresql-checkpoints` branch. The database infrastructure is
> present there, while conversation APIs and UI arrive in later reviewed steps.

## 前置条件

- Python `3.12`。
- [uv](https://docs.astral.sh/uv/)。
- Node.js `22` 或更高版本。
- Corepack（Node 自带；用于使用项目固定的 `pnpm@9.12.0`）。
- 一个支持 OpenAI-compatible Chat Completions API 的模型服务及其 API Key；若只运行测试，不需要 Key。

## 首次安装与配置

在两个应用目录分别安装依赖：

```bash
# 后端
cd backend
uv sync --all-groups

# 前端
cd ../frontend
corepack enable
pnpm install --frozen-lockfile
```

### 配置后端 Provider

真实配置只保存在 `backend/.env`，不会提交。复制模板：

```bash
cd backend
cp .env.example .env
```

本项目只读取带 `TEMPLATE_` 前缀的变量。这样操作系统中已有的 `OPENAI_API_KEY` 不会覆盖本项目配置。不要使用旧的 `OPENAI_*` 或 `APP_LOG_*` 名称。

OpenAI 或其他兼容服务的示例：

```dotenv
TEMPLATE_OPENAI_API_KEY=replace-with-your-provider-key
# OpenAI 官方服务可留空；兼容服务填写其 API 根地址。
TEMPLATE_OPENAI_BASE_URL=
TEMPLATE_OPENAI_MODEL=gpt-4.1-mini

TEMPLATE_APP_LOG_LEVEL=INFO
# 留空时仅输出到启动后端的终端。
TEMPLATE_APP_LOG_FILE=
TEMPLATE_APP_LOG_MESSAGE_PREVIEWS=false
```

智谱 GLM 的 OpenAI-compatible 示例（模型名需替换为你的账号实际可用且支持工具调用的模型）：

```dotenv
TEMPLATE_OPENAI_API_KEY=replace-with-your-glm-api-key
TEMPLATE_OPENAI_BASE_URL=https://open.bigmodel.cn/api/paas/v4/
TEMPLATE_OPENAI_MODEL=glm-4-flash

TEMPLATE_APP_LOG_LEVEL=INFO
TEMPLATE_APP_LOG_FILE=
TEMPLATE_APP_LOG_MESSAGE_PREVIEWS=false
```

只填写 API Key 原始值，不要加 `Bearer `、`Authorization:`、引号或多余空格。`TEMPLATE_OPENAI_BASE_URL` 为空时使用 OpenAI 默认地址；填写时必须是 Provider 的兼容 API 根地址。

`TEMPLATE_APP_LOG_FILE` 可选，例如 `logs/backend.log`。设定后后端会创建目录，并按单文件 5 MiB、保留 3 个备份轮转。日志默认写入终端且只应包含生命周期元数据/错误，不主动记录 API Key、Authorization、完整请求体、完整对话或 Provider 原始响应。`TEMPLATE_APP_LOG_MESSAGE_PREVIEWS` 当前默认关闭，供未来受限本地调试策略预留。

前端的 `frontend/.env` 是可选项；它只允许公开的 Vite 变量：

```bash
cd frontend
cp .env.example .env
```

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

绝不要在 `VITE_*` 变量中放模型 Key 或其他秘密。默认值已经是 `http://127.0.0.1:8000`，本地开发通常无需创建前端 `.env`。

## 本地启动

日常开发建议直接在宿主机的两个终端运行应用，以便查看热重载和日志。

当使用 PostgreSQL persistence 分支时，先从仓库根目录启动数据库基础设施；这不会容器化后端或前端：

```bash
docker compose up -d postgres
cd backend
uv run python -m app.db.checkpoint_setup
```

checkpoint 初始化始终显式运行，不由 FastAPI 启动自动执行。Alembic 应用迁移与会话 API 会在后续已审查步骤加入。

终端 1：

```bash
cd backend
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

终端 2：

```bash
cd frontend
pnpm run dev
```

Vite 会打印本地访问地址（通常是 `http://localhost:5173/`）。前端发往 `/api/v1/...` 的请求由 Vite `/api` proxy 转发至 `VITE_API_BASE_URL`，所以开发时不需要让浏览器直接访问 8000 端口，也不需要额外配置 CORS。

如果前端服务在 WSL/Linux 中运行、而要从 Windows 浏览器访问，若 `localhost` 端口转发不可用，可用 Vite 输出的 Network 地址，或显式启动：

```bash
pnpm run dev -- --host 0.0.0.0
```

后端健康检查不依赖模型 Key：

```bash
curl http://127.0.0.1:8000/api/v1/health
```

预期响应：

```json
{"status":"ok"}
```

FastAPI 的交互式 API 文档位于 `http://127.0.0.1:8000/docs`。

## API 契约

### `GET /api/v1/health`

返回 HTTP `200` 和：

```json
{"status":"ok"}
```

它只表示 HTTP 应用可用，不会验证 API Key、Provider 连通性或模型权限。

### `POST /api/v1/chat/stream`

请求是 JSON。`messages` 必须为 1 至 50 条，角色只能为 `user` 或 `assistant`，每条内容在 trim 后必须非空且不超过 8,000 个字符；最后一条必须是 `user`。

```json
{
  "messages": [
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好！有什么可以帮助你的？"},
    {"role": "user", "content": "请介绍这个模板；必要时调用工具。"}
  ]
}
```

这是一个 SSE 响应，帧格式为：

```text
event: token
data: {"text":"..."}

event: error
data: {"code":"chat_stream_failed","message":"Unable to generate a response right now."}

event: done
data: {}

```

成功时会产生零个或多个 `token`，最后一个事件为 `done`。流开始后若失败，会产生一个 `error`，且不会再附加 `done`。在响应开始前发现的请求校验失败返回普通 HTTP `422` JSON：

```json
{"code":"validation_error","message":"The request is invalid."}
```

可用下面的命令直接观察流；不需要在命令中写入任何密钥，因为凭据只在 `backend/.env` 中：

```bash
curl -N \
  -X POST http://127.0.0.1:8000/api/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "请介绍这个模板；必要时调用工具。"}
    ]
  }'
```

## 质量检查

这些检查使用 mock，不需要真实 API Key 或外部模型调用。

后端：

```bash
cd backend
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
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

注意测试的正确写法是 `pnpm run test --run`；不要写成 `pnpm test --run`，后者可能被 pnpm 当作自身参数解析。

## 排查

- **健康检查成功，但聊天返回 `provider_configuration_error`**：检查 `backend/.env` 是否存在，并使用了非空的 `TEMPLATE_OPENAI_API_KEY`。修改 `.env` 后应完全停止并重启 Uvicorn；不要依赖 reload 自动读取环境文件。
- **聊天返回 `chat_stream_failed`**：后端终端会有诊断日志。优先检查 Provider Key、Base URL、模型名、账户权限以及模型是否支持 tool/function calling。浏览器只会收到安全错误，不会显示 Provider 原始异常。
- **系统已有 `OPENAI_API_KEY`**：不要删除系统变量；项目应使用 `TEMPLATE_OPENAI_API_KEY`。若仍看到旧配置，确认 `.env` 的新变量名拼写正确并重启后端。
- **前端显示但发送失败**：确认 FastAPI 正在运行于 `VITE_API_BASE_URL` 指向的地址。开发服务器只代理 `/api` 请求；直接在浏览器打开前端不代表后端已经启动。
- **编辑器显示 `react/jsx-runtime` 不存在**：在 `frontend/` 运行 `pnpm install --frozen-lockfile`，并让编辑器使用该目录的工作区 TypeScript（必要时重启 TypeScript Server）。

## 后续演进

PostgreSQL、会话持久化、LangGraph checkpoint、Docker 基础设施、生产 CORS/部署、以及以 Langfuse 为候选的观测适配层，都会作为后续独立能力加入。它们不应改变现有的 `/api/v1/chat/stream` SSE 客户端契约，也不应把 Provider 密钥暴露给浏览器。
