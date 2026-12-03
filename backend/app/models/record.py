from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, id_column

if TYPE_CHECKING:
    from app.models.appointment import Appointment


class MedicalRecord(TimestampMixin, db.Model):
    """The clinical outcome of one visit: at most one per appointment."""

    __tablename__ = "medical_records"

    id: Mapped[int] = id_column()
    appointment_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("appointments.id"), unique=True, nullable=False
    )
    diagnosis: Mapped[str] = mapped_column(sa.Text, nullable=False)
    treatment_notes: Mapped[str | None] = mapped_column(sa.Text)
    created_by: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("users.id"), nullable=False
    )

    appointment: Mapped["Appointment"] = relationship(back_populates="record")
    prescription_items: Mapped[list["PrescriptionItem"]] = relationship(
        back_populates="record",
        cascade="all, delete-orphan",
        order_by="PrescriptionItem.id",
    )


class PrescriptionItem(TimestampMixin, db.Model):
    __tablename__ = "prescription_items"
    __table_args__ = (sa.CheckConstraint("duration_days > 0", name="duration_days_positive"),)

    id: Mapped[int] = id_column()
    record_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("medical_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    medicine: Mapped[str] = mapped_column(sa.Text, nullable=False)
    dosage: Mapped[str | None] = mapped_column(sa.Text)
    frequency: Mapped[str | None] = mapped_column(sa.Text)
    duration_days: Mapped[int | None] = mapped_column(sa.SmallInteger)
    instructions: Mapped[str | None] = mapped_column(sa.Text)

    record: Mapped[MedicalRecord] = relationship(back_populates="prescription_items")
