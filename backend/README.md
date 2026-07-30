# Backend

FastAPI 和 LangGraph 后端。完整的仓库级运行说明、API 契约、GLM/OpenAI-compatible 配置和排查步骤在根目录 [README.md](../README.md)。

## 快速开始

需要 Python 3.12 和 `uv`：

```bash
uv sync --all-groups
cp .env.example .env
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`.env` 必须使用项目专属变量，而不是系统常见的 `OPENAI_*` 名称：

```dotenv
TEMPLATE_OPENAI_API_KEY=replace-with-your-provider-key
TEMPLATE_OPENAI_BASE_URL=
TEMPLATE_OPENAI_MODEL=gpt-4.1-mini

TEMPLATE_APP_LOG_LEVEL=INFO
TEMPLATE_APP_LOG_FILE=
TEMPLATE_APP_LOG_MESSAGE_PREVIEWS=false
```

`TEMPLATE_OPENAI_BASE_URL` 留空时使用 OpenAI 默认地址；使用兼容服务时填写服务的 API 根地址。所有模型凭据仅放在这个后端 `.env`，不要提交，也不要传入前端。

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
