"""Schema metadata checks that do not need a database connection."""

from __future__ import annotations

from app.db.base import Base
from app.db.models import Conversation, Message


def test_application_metadata_contains_the_persistent_history_tables() -> None:
    assert set(Base.metadata.tables) == {"conversations", "messages"}
    assert Conversation.__tablename__ == "conversations"
    assert Message.__tablename__ == "messages"


def test_messages_use_database_enforced_role_and_status_boundaries() -> None:
    constraints = {constraint.name for constraint in Message.__table__.constraints}

    assert constraints >= {"ck_messages_role", "ck_messages_status"}
