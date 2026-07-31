"""Schema metadata checks that do not need a database connection."""

from __future__ import annotations

from app.db.base import Base
from app.db.models import Conversation, Message, RefreshSession, User


def test_application_metadata_contains_identity_session_and_history_tables() -> None:
    assert set(Base.metadata.tables) == {
        "conversations",
        "messages",
        "refresh_sessions",
        "users",
    }
    assert User.__tablename__ == "users"
    assert RefreshSession.__tablename__ == "refresh_sessions"
    assert Conversation.__tablename__ == "conversations"
    assert Message.__tablename__ == "messages"


def test_messages_use_database_enforced_role_and_status_boundaries() -> None:
    constraints = {constraint.name for constraint in Message.__table__.constraints}

    assert constraints >= {"ck_messages_role", "ck_messages_status"}


def test_conversations_belong_to_a_database_user() -> None:
    owner = Conversation.__table__.c.owner_id

    assert owner.nullable is False
    assert {foreign_key.target_fullname for foreign_key in owner.foreign_keys} == {
        "users.id"
    }


def test_refresh_sessions_protect_token_digests_and_track_rotation_families() -> None:
    columns = RefreshSession.__table__.c
    unique_constraints = {
        tuple(constraint.columns.keys())
        for constraint in RefreshSession.__table__.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }

    assert columns.token_digest.type.length == 64
    assert columns.parent_id.nullable is True
    assert columns.revoked_at.nullable is True
    assert columns.rotated_at.nullable is True
    assert ("token_digest",) in unique_constraints
    assert {
        foreign_key.target_fullname for foreign_key in columns.user_id.foreign_keys
    } == {"users.id"}
