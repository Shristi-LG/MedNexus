import enum
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import id_column, pg_enum


class AuditOutcome(enum.StrEnum):
    SUCCESS = "success"
    DENIED = "denied"


class AuditLog(db.Model):
    """Append-only record of clinical access and security events.

    No foreign keys, so the history survives any change to other tables. The database
    refuses UPDATE, DELETE and TRUNCATE on this table (see migration 0002).
    """

    __tablename__ = "audit_logs"
    __table_args__ = (
        sa.Index("ix_audit_logs_patient_id_occurred_at", "patient_id", "occurred_at"),
        sa.Index("ix_audit_logs_actor_id_occurred_at", "actor_id", "occurred_at"),
        sa.Index("ix_audit_logs_action_occurred_at", "action", "occurred_at"),
    )

    id: Mapped[int] = id_column()
    occurred_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    actor_id: Mapped[int | None] = mapped_column(sa.BigInteger)
    actor_role: Mapped[str | None] = mapped_column(sa.Text)
    action: Mapped[str] = mapped_column(sa.Text, nullable=False)
    resource_type: Mapped[str | None] = mapped_column(sa.Text)
    resource_id: Mapped[int | None] = mapped_column(sa.BigInteger)
    patient_id: Mapped[int | None] = mapped_column(sa.BigInteger)
    outcome: Mapped[AuditOutcome] = mapped_column(
        pg_enum(AuditOutcome, "audit_outcome"), nullable=False
    )
    request_id: Mapped[str | None] = mapped_column(sa.Text)
    ip_address: Mapped[str | None] = mapped_column(sa.Text)
    user_agent: Mapped[str | None] = mapped_column(sa.Text)
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb")
    )
