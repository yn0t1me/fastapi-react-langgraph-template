"""Add local accounts and rotating refresh sessions.

Revision ID: 20260731_01
Revises: 20260730_01
Create Date: 2026-07-31 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260731_01"
down_revision: str | None = "20260730_01"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def _require_empty_anonymous_conversations() -> None:
    """Refuse the deliberate breaking owner-schema change when data exists."""

    has_conversations = (
        op.get_bind()
        .execute(sa.text("SELECT EXISTS (SELECT 1 FROM conversations)"))
        .scalar_one()
    )
    if has_conversations:
        msg = (
            "Authentication migration requires an empty local conversations table. "
            "Export needed data, then explicitly reset the local database before "
            "running Alembic; anonymous owner IDs are not migrated or claimed."
        )
        raise RuntimeError(msg)


def upgrade() -> None:
    """Create account/session tables and replace anonymous conversation ownership."""

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "refresh_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_digest", sa.String(length=64), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_used_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("idle_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["refresh_sessions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_digest"),
    )
    op.create_index("ix_refresh_sessions_family_id", "refresh_sessions", ["family_id"])
    op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"])

    _require_empty_anonymous_conversations()
    op.alter_column(
        "conversations",
        "owner_id",
        existing_type=sa.String(length=128),
        type_=postgresql.UUID(as_uuid=True),
        postgresql_using="owner_id::uuid",
        existing_nullable=False,
    )
    op.create_foreign_key(
        "fk_conversations_owner_id_users",
        "conversations",
        "users",
        ["owner_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    """Remove authentication tables and restore the anonymous owner column type."""

    op.drop_constraint(
        "fk_conversations_owner_id_users", "conversations", type_="foreignkey"
    )
    op.alter_column(
        "conversations",
        "owner_id",
        existing_type=postgresql.UUID(as_uuid=True),
        type_=sa.String(length=128),
        postgresql_using="owner_id::text",
        existing_nullable=False,
    )
    op.drop_index("ix_refresh_sessions_user_id", table_name="refresh_sessions")
    op.drop_index("ix_refresh_sessions_family_id", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")
    op.drop_table("users")
