import enum
from datetime import date, datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, id_column, pg_enum

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.doctor import DoctorProfile


class Role(enum.StrEnum):
    ADMIN = "admin"
    DOCTOR = "doctor"
    PATIENT = "patient"


BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id: Mapped[int] = id_column()
    email: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(sa.Text, nullable=False)
    full_name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    role: Mapped[Role] = mapped_column(pg_enum(Role, "user_role"), nullable=False)
    is_blacklisted: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
    # Soft delete: users are deactivated, never removed, so clinical records survive.
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    deactivated_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    # No delete cascades: rows that hold clinical data are never removed via the ORM.
    patient_profile: Mapped["PatientProfile | None"] = relationship(
        back_populates="user", uselist=False
    )
    doctor_profile: Mapped["DoctorProfile | None"] = relationship(
        back_populates="user", uselist=False
    )

    @property
    def can_sign_in(self) -> bool:
        return self.is_active and not self.is_blacklisted

    def __repr__(self) -> str:
        return f"<User {self.id} {self.role.value}>"


class PatientProfile(TimestampMixin, db.Model):
    __tablename__ = "patient_profiles"
    __table_args__ = (
        sa.CheckConstraint(
            sa.text("blood_group IN (" + ", ".join(f"'{g}'" for g in BLOOD_GROUPS) + ")"),
            name="blood_group_valid",
        ),
    )

    user_id: Mapped[int] = mapped_column(sa.BigInteger, sa.ForeignKey("users.id"), primary_key=True)
    date_of_birth: Mapped[date | None] = mapped_column(sa.Date)
    gender: Mapped[str | None] = mapped_column(sa.Text)
    phone: Mapped[str | None] = mapped_column(sa.Text)
    blood_group: Mapped[str | None] = mapped_column(sa.Text)

    user: Mapped[User] = relationship(back_populates="patient_profile")
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="patient")
