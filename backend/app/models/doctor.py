from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, id_column

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.department import Department
    from app.models.user import User


class DoctorProfile(TimestampMixin, db.Model):
    __tablename__ = "doctor_profiles"
    __table_args__ = (
        sa.CheckConstraint("experience_years >= 0", name="experience_years_non_negative"),
    )

    user_id: Mapped[int] = mapped_column(sa.BigInteger, sa.ForeignKey("users.id"), primary_key=True)
    department_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("departments.id"), nullable=False, index=True
    )
    specialization: Mapped[str | None] = mapped_column(sa.Text)
    experience_years: Mapped[int | None] = mapped_column(sa.SmallInteger)
    education: Mapped[str | None] = mapped_column(sa.Text)
    bio: Mapped[str | None] = mapped_column(sa.Text)

    user: Mapped["User"] = relationship(back_populates="doctor_profile")
    department: Mapped["Department"] = relationship(back_populates="doctors")
    availability_blocks: Mapped[list["AvailabilityBlock"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan"
    )
    appointments: Mapped[list["Appointment"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan"
    )


class AvailabilityBlock(TimestampMixin, db.Model):
    __tablename__ = "availability_blocks"
    __table_args__ = (sa.CheckConstraint("ends_at > starts_at", name="ends_after_start"),)

    id: Mapped[int] = id_column()
    doctor_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("doctor_profiles.user_id"), nullable=False, index=True
    )
    starts_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)

    doctor: Mapped[DoctorProfile] = relationship(back_populates="availability_blocks")
