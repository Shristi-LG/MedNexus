"""Shared column helpers. All timestamps are TIMESTAMPTZ and stored in UTC."""

import enum
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


def pg_enum(enum_cls: type[enum.Enum], name: str, *, create_type: bool = True) -> sa.Enum:
    """A PostgreSQL ENUM that stores the members' lowercase values, not their names."""
    return sa.Enum(
        enum_cls,
        name=name,
        values_callable=lambda members: [m.value for m in members],
        validate_strings=True,
        create_type=create_type,
    )


def id_column() -> Mapped[int]:
    return mapped_column(sa.BigInteger, sa.Identity(), primary_key=True)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        onupdate=utcnow,
        nullable=False,
    )
