# Backend

This directory will contain the FastAPI and LangGraph application. The current
step establishes its `uv` project metadata, quality-tool configuration, and
safe environment-file template only. HTTP routes, graph code, and logging
implementation are added in later reviewed steps.

After the lockfile is present, install development dependencies with:

```bash
uv sync --all-groups
```
