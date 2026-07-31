"""Shared SQLAlchemy metadata for application-owned persistence tables."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for tables managed by this application's Alembic revisions."""
