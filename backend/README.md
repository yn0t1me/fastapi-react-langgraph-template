# Backend

FastAPI 和 LangGraph 后端。完整的仓库级运行说明、API 契约、GLM/OpenAI-compatible 配置和排查步骤在根目录 [README.md](../README.md)。

## 快速开始

需要 Python 3.12 和 `uv`：

```bash
uv sync --all-groups
cp .env.example .env
# In the repository root, start only local database infrastructure:
# docker compose up -d postgres
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`.env` 必须使用项目专属变量，而不是系统常见的 `OPENAI_*` 名称：

```dotenv
TEMPLATE_OPENAI_API_KEY=replace-with-your-provider-key
TEMPLATE_OPENAI_BASE_URL=
TEMPLATE_OPENAI_MODEL=gpt-4.1-mini

TEMPLATE_POSTGRES_URL=postgresql+asyncpg://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/fastapi_langgraph
TEMPLATE_CHECKPOINT_POSTGRES_URL=postgresql://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/fastapi_langgraph

TEMPLATE_APP_LOG_LEVEL=INFO
TEMPLATE_APP_LOG_FILE=
TEMPLATE_APP_LOG_MESSAGE_PREVIEWS=false
```

`TEMPLATE_OPENAI_BASE_URL` 留空时使用 OpenAI 默认地址；使用兼容服务时填写服务的 API 根地址。所有模型凭据仅放在这个后端 `.env`，不要提交，也不要传入前端。

## PostgreSQL Infrastructure

PostgreSQL is the only service managed by Docker Compose. Run FastAPI and the
frontend from their normal host terminals. The Compose defaults use the local
`postgres:16-alpine` image and are for development only; change credentials in
a real environment file or deployment configuration before using a shared
database.

From the repository root:

```bash
docker compose up -d postgres
cd backend
uv run alembic upgrade head
uv run python -m app.db.checkpoint_setup
```

`alembic upgrade head` creates/upgrades application-owned tables. The explicit
checkpointer command creates/upgrades only LangGraph-owned checkpoint tables.
Neither command is called by FastAPI startup.

To run the PostgreSQL integration checks after the service is healthy:

```bash
uv run pytest -o addopts="" -m integration
```

健康检查：

```bash
curl http://127.0.0.1:8000/api/v1/health
```

质量检查：

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
```
