# FastAPI + React + LangGraph Template

一个面向个人复用的全栈 AI 应用模板，计划将 FastAPI、Vite React 和
LangGraph 组合为可本地开发、可验证的起点。

> 当前状态：应用脚手架尚未实现。本 README 记录已确认的首个里程碑设计；
> 下文的目录、文件和命令均为计划内容，不能在当前仓库直接执行。

## 已确认的架构

计划中的仓库由两个独立运行的应用组成：

```text
frontend/ (Vite + React + TypeScript + pnpm)
  浏览器内存中的多轮聊天状态
  通过流式 HTTP 请求读取响应
        |
        v
backend/ (FastAPI + Python + uv)
  请求校验 -> LangGraph agent -> SSE 响应
                         |
                         v
              OpenAI-compatible API 和安全演示工具
```

FastAPI 是唯一的模型提供商凭据和 LangGraph 边界；浏览器不会接触提供商密钥
或图实现细节。公开 HTTP API 将使用 `/api/v1` 前缀，首批端点计划为健康检查
和聊天流端点。前端在每一轮提交浏览器内存中的完整消息历史，并增量渲染 SSE
事件；刷新页面会清空历史。

开发时计划在宿主机的两个终端分别运行后端与前端，以保留日志、调试器和热更新。
Docker Compose 留给后续可选的基础设施服务，不作为日常启动应用的前提。

## 首个里程碑

首个里程碑只建立可运行的端到端聊天工作流：

- FastAPI 健康检查、经过校验的聊天请求，以及客户端安全的错误协议。
- 一个可流式输出的 LangGraph agent loop，可条件调用无副作用、只读的本地演示工具。
- Vite + React + TypeScript 聊天界面，支持多轮上下文、生成状态、停止流和错误提示。
- 后端使用 `uv` 与提交的锁文件；前端使用 `pnpm`、Corepack 与提交的锁文件。
- 后端单元/API 边界测试与前端单元/组件测试；模型和流均通过 mock 测试，不需要真实密钥或外部提供商。

本里程碑不包含认证、数据库持久化、长期记忆、LangGraph 持久化 checkpoint、
生产部署、CI/CD、外部可观测性平台、浏览器端到端测试，或具有任意文件、网络、
shell、写入权限的工具。

## 环境配置策略

真实环境文件和凭据始终不提交到版本控制。后端计划在启动时加载自己的本地
`.env`，其中包含模型提供商配置及可选的本地日志配置；前端只保留与浏览器可见
的开发 API 配置，绝不放入提供商凭据。

以下示例文件将在相应脚手架创建时加入仓库，用于记录必需和可选配置，但不包含
真实秘密：

- `backend/.env.example`（计划添加）
- `frontend/.env.example`（计划添加）

届时请从示例文件复制生成各自的本地 `.env`，再填写本机配置。根目录
`.gitignore` 会忽略真实环境文件及常见生成物。

## 计划中的本地工作流

在脚手架完成后，推荐先启用 Corepack，再分别在后端与前端目录安装依赖、运行
开发服务和质量检查。以下仅是预期命令示例；准确脚本以届时提交的项目配置为准：

```bash
# 计划：后端
cd backend && uv sync --all-groups
cd backend && uv run pytest
cd backend && uv run ruff check .
cd backend && uv run ruff format --check .

# 计划：前端
cd frontend && corepack enable && pnpm install --frozen-lockfile
cd frontend && pnpm lint
cd frontend && pnpm test --run
cd frontend && pnpm build
```

后端和前端的实际启动命令、所需运行时版本及完整验证步骤会随各自脚手架一同
写入此文档。所有质量检查都应在没有真实 API 密钥、没有真实模型调用的情况下
通过。

## 后续扩展

后续可以在不改变前端流式契约的前提下，增加持久化服务、数据库、LangGraph
checkpoint、Docker Compose 基础设施及可观测性适配层。新图和提供商适配应继续
保留在后端边界之后，避免将密钥或 LangGraph 内部实现泄露给浏览器。
