"""Departments, doctors and bookable slots: visible to any signed-in user."""

from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.errors import NotFound, ValidationFailed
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
from app.services import get_or_404, to_utc

DEFAULT_SLOT_WINDOW = timedelta(days=14)
MAX_SLOT_WINDOW = timedelta(days=31)


def _active_doctors():
    return (
        select(DoctorProfile)
        .join(DoctorProfile.user)
        .where(User.is_active.is_(True), User.is_blacklisted.is_(False))
    )


def list_departments() -> list[dict]:
    counts = dict(
        db.session.execute(
            _active_doctors()
            .with_only_columns(DoctorProfile.department_id, func.count())
            .group_by(DoctorProfile.department_id)
        ).all()
    )
    departments = db.session.scalars(select(Department).order_by(Department.name))
    return [
        {
            "id": d.id,
            "name": d.name,
            "description": d.description,
            "doctor_count": counts.get(d.id, 0),
        }
        for d in departments
    ]


def department_doctors(department_id: int) -> list[DoctorProfile]:
    get_or_404(Department, department_id, "Department not found.")
    query = _active_doctors().where(DoctorProfile.department_id == department_id)
    return list(db.session.scalars(query.order_by(User.full_name)))


def get_doctor(doctor_id: int) -> DoctorProfile:
    doctor = db.session.scalar(_active_doctors().where(DoctorProfile.user_id == doctor_id))
    if doctor is None:
        raise NotFound("Doctor not found.")
    return doctor


def busy_periods(doctor_id: int, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    """The doctor's non-cancelled appointments that overlap [start, end)."""
    rows = db.session.execute(
        select(Appointment.starts_at, Appointment.ends_at).where(
            Appointment.doctor_id == doctor_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.ends_at > start,
            Appointment.starts_at < end,
        )
    )
    return [tuple(r) for r in rows]


def open_slots(doctor_id: int, from_: datetime | None, to: datetime | None) -> list[dict]:
    """Availability blocks split into fixed-length slots, minus booked and past ones."""
    doctor = get_doctor(doctor_id)
    now = utcnow()
    start = max(to_utc(from_) or now, now)
    end = to_utc(to) or start + DEFAULT_SLOT_WINDOW
    if end <= start:
        return []
    if end - start > MAX_SLOT_WINDOW:
        raise ValidationFailed(
            "The date range can be at most 31 days.", details={"to": ["Range too long."]}
        )

    length = timedelta(minutes=doctor.slot_minutes)
    blocks = db.session.scalars(
        select(AvailabilityBlock)
        .where(
            AvailabilityBlock.doctor_id == doctor_id,
            AvailabilityBlock.ends_at > start,
            AvailabilityBlock.starts_at < end,
        )
        .order_by(AvailabilityBlock.starts_at)
    )
    busy = busy_periods(doctor_id, start, end)

    slots = []
    for block in blocks:
        slot_start = block.starts_at
        while slot_start + length <= block.ends_at:
            slot_end = slot_start + length
            free = not any(b_start < slot_end and b_end > slot_start for b_start, b_end in busy)
            if start <= slot_start < end and free:
                slots.append({"starts_at": slot_start, "ends_at": slot_end})
            slot_start = slot_end
    return slots
