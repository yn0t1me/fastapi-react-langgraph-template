"""Database configuration tests that must remain independent of Docker."""

from __future__ import annotations

import pytest
from app.config import Settings
from app.db.session import DatabaseConfigurationError, create_database_engine


def test_database_engine_requires_project_prefixed_postgres_url() -> None:
    with pytest.raises(DatabaseConfigurationError, match="TEMPLATE_POSTGRES_URL"):
        create_database_engine(Settings(_env_file=None))


async def test_database_engine_uses_the_configured_async_url() -> None:
    settings = Settings(
        _env_file=None,
        postgres_url="postgresql+asyncpg://example:example@db.example.test/template",
    )

    engine = create_database_engine(settings)
    try:
        assert (
            str(engine.url)
            == "postgresql+asyncpg://example:***@db.example.test/template"
        )
    finally:
        await engine.dispose()
