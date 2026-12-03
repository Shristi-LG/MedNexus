import enum
from datetime import datetime
from typing import TYPE_CHECKING, Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, id_column, pg_enum

if TYPE_CHECKING:
    from app.models.doctor import DoctorProfile
    from app.models.user import PatientProfile


class AppointmentStatus(enum.StrEnum):
    BOOKED = "booked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Appointment(TimestampMixin, db.Model):
    __tablename__ = "appointments"
    __table_args__ = (
        sa.CheckConstraint("ends_at > starts_at", name="ends_after_start"),
        sa.Index("ix_appointments_doctor_id_starts_at", "doctor_id", "starts_at"),
        sa.Index("ix_appointments_patient_id_starts_at", "patient_id", "starts_at"),
    )

    id: Mapped[int] = id_column()
    patient_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("patient_profiles.user_id"), nullable=False
    )
    doctor_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("doctor_profiles.user_id"), nullable=False
    )
    starts_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    status: Mapped[AppointmentStatus] = mapped_column(
        pg_enum(AppointmentStatus, "appointment_status"),
        nullable=False,
        default=AppointmentStatus.BOOKED,
        server_default=AppointmentStatus.BOOKED.value,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    # Clinical fields carried over from v1. Milestone 3 moves them into
    # medical_records and prescription_items.
    diagnosis: Mapped[str | None] = mapped_column(sa.Text)
    treatment_notes: Mapped[str | None] = mapped_column(sa.Text)
    prescription: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    patient: Mapped["PatientProfile"] = relationship(back_populates="appointments")
    doctor: Mapped["DoctorProfile"] = relationship(back_populates="appointments")
