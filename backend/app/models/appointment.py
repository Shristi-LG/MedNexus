import enum
from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, id_column, pg_enum

if TYPE_CHECKING:
    from app.models.doctor import DoctorProfile
    from app.models.record import MedicalRecord
    from app.models.user import PatientProfile


class AppointmentStatus(enum.StrEnum):
    BOOKED = "booked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class VisitType(enum.StrEnum):
    CONSULTATION = "consultation"
    FOLLOW_UP = "follow_up"
    EMERGENCY = "emergency"


_ACTIVE = sa.text("status <> 'cancelled'")
_PERIOD = sa.func.tstzrange(sa.column("starts_at"), sa.column("ends_at"))


class Appointment(TimestampMixin, db.Model):
    __tablename__ = "appointments"
    __table_args__ = (
        sa.CheckConstraint("ends_at > starts_at", name="ends_after_start"),
        sa.Index("ix_appointments_doctor_id_starts_at", "doctor_id", "starts_at"),
        sa.Index("ix_appointments_patient_id_starts_at", "patient_id", "starts_at"),
        # No double booking, enforced by the database even under concurrent requests:
        # a doctor's (and a patient's) non-cancelled appointments may never overlap.
        # Stricter than a unique index on starts_at, which misses overlaps with
        # different start times (e.g. after a doctor changes their slot length).
        ExcludeConstraint(
            ("doctor_id", "="),
            (_PERIOD, "&&"),
            using="gist",
            where=_ACTIVE,
            name="ex_appointments_doctor_no_overlap",
        ),
        ExcludeConstraint(
            ("patient_id", "="),
            (_PERIOD, "&&"),
            using="gist",
            where=_ACTIVE,
            name="ex_appointments_patient_no_overlap",
        ),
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
    visit_type: Mapped[VisitType] = mapped_column(
        pg_enum(VisitType, "visit_type"),
        nullable=False,
        default=VisitType.CONSULTATION,
        server_default=VisitType.CONSULTATION.value,
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        pg_enum(AppointmentStatus, "appointment_status"),
        nullable=False,
        default=AppointmentStatus.BOOKED,
        server_default=AppointmentStatus.BOOKED.value,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    patient: Mapped["PatientProfile"] = relationship(back_populates="appointments")
    doctor: Mapped["DoctorProfile"] = relationship(back_populates="appointments")
    record: Mapped["MedicalRecord | None"] = relationship(
        back_populates="appointment", uselist=False
    )
