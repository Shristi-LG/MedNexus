import enum
import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.appointment import VisitType
from app.models.base import TimestampMixin, pg_enum


class ExportStatus(enum.StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class ExportJob(TimestampMixin, db.Model):
    """A requested CSV export of a patient's history; the file is kept for 24 hours."""

    __tablename__ = "export_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requested_by: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("users.id"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("patient_profiles.user_id"), nullable=False
    )
    visit_type: Mapped[VisitType | None] = mapped_column(
        pg_enum(VisitType, "visit_type", create_type=False)
    )
    status: Mapped[ExportStatus] = mapped_column(
        pg_enum(ExportStatus, "export_status"),
        nullable=False,
        default=ExportStatus.PENDING,
        server_default=ExportStatus.PENDING.value,
    )
    row_count: Mapped[int | None] = mapped_column(sa.Integer)
    content: Mapped[str | None] = mapped_column(sa.Text)
    error: Mapped[str | None] = mapped_column(sa.Text)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
