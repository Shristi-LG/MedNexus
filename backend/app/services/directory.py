from datetime import timedelta

from sqlalchemy import select

from app.extensions import db
from app.models import (
    Appointment,
    AppointmentStatus,
    AvailabilityBlock,
    Department,
    DoctorProfile,
    User,
    utcnow,
)
from app.services import get_or_404

SLOT_LENGTH = timedelta(hours=1)  # v1 behaviour; per-doctor slot length comes in Milestone 3


def list_departments() -> list[Department]:
    return list(db.session.scalars(select(Department).order_by(Department.name)))


def department_with_doctors(department_id: int) -> tuple[Department, list[DoctorProfile]]:
    department = get_or_404(Department, department_id, "Department not found.")
    doctors = db.session.scalars(
        select(DoctorProfile)
        .join(DoctorProfile.user)
        .where(
            DoctorProfile.department_id == department.id,
            User.is_active.is_(True),
            User.is_blacklisted.is_(False),
        )
        .order_by(User.full_name)
    )
    return department, list(doctors)


def open_slots(doctor_id: int) -> list:
    """Hourly slots inside the doctor's future availability blocks, minus booked ones."""
    get_or_404(DoctorProfile, doctor_id, "Doctor not found.")
    now = utcnow()
    blocks = list(
        db.session.scalars(
            select(AvailabilityBlock)
            .where(AvailabilityBlock.doctor_id == doctor_id, AvailabilityBlock.ends_at > now)
            .order_by(AvailabilityBlock.starts_at)
        )
    )
    if not blocks:
        return []

    booked = set(
        db.session.scalars(
            select(Appointment.starts_at).where(
                Appointment.doctor_id == doctor_id,
                Appointment.status == AppointmentStatus.BOOKED,
                Appointment.starts_at >= blocks[0].starts_at,
                Appointment.starts_at < blocks[-1].ends_at,
            )
        )
    )

    next_hour = now.replace(minute=0, second=0, microsecond=0) + SLOT_LENGTH
    slots = []
    for block in blocks:
        current = block.starts_at if block.starts_at >= now else next_hour
        while current < block.ends_at:
            if current not in booked:
                slots.append(current)
            current += SLOT_LENGTH
    return slots
