# PostgreSQL Checkpoint Research

## Local Evidence (2026-07-30)

- Backend uses Python 3.12, `langgraph==1.2.10`, and
  `langchain-openai==1.4.1`.
- Docker Compose is installed locally (`v2.40.3-desktop.1`).
- The existing graph compiles without a checkpointer and the API submits full
  browser-memory history to `POST /api/v1/chat/stream`.

## Dependency Compatibility

- PyPI metadata for `langgraph-checkpoint-postgres==3.1.0` requires
  `langgraph-checkpoint>=4.1.0,<5.0.0`, `psycopg>=3.2.0`, and
  `psycopg-pool>=3.2.0`. The current lock resolves
  `langgraph-checkpoint==4.1.1`, so this package is compatible.
- `AsyncPostgresSaver` provides `setup()` for its own checkpoint schema and
  `adelete_thread(thread_id)` to delete its `checkpoints`, `checkpoint_blobs`,
  and `checkpoint_writes` rows. Application tables should use Alembic; the
  checkpointer's own schema setup must be explicit and documented rather than
  silently run at FastAPI startup.

## Consequences

- Compile one graph with a long-lived async PostgreSQL saver and pass
  `config={"configurable": {"thread_id": conversation.thread_id}}` for every
  conversation operation.
- Persisted visible messages and LangGraph checkpoint state serve different
  purposes: UI/history queries read application tables; execution recovery reads
  the checkpointer.
- A stopped provider request cannot resume at its exact token. Resuming the
  latest checkpoint may rerun pending graph work and creates a new assistant
  message, preserving the prior partial row as `interrupted`.
