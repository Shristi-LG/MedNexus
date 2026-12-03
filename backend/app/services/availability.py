"""Doctor availability, kept in v1's morning/evening shape until Milestone 3."""

from datetime import UTC, date, datetime, time

from sqlalchemy import delete, select

from app.errors import BadRequest
from app.extensions import db
from app.models import Appointment, AppointmentStatus, AvailabilityBlock, DoctorProfile, utcnow

SESSIONS = {
    "morning": (time(8, 0), time(12, 0)),
    "evening": (time(16, 0), time(21, 0)),
}


def _window(day: date, session: str) -> tuple[datetime, datetime]:
    start, end = SESSIONS[session]
    return (
        datetime.combine(day, start, tzinfo=UTC),
        datetime.combine(day, end, tzinfo=UTC),
    )


def _parse_day(value) -> date | None:
    try:
        return datetime.fromisoformat(str(value)).date()
    except ValueError:
        return None


def replace_future_availability(doctor: DoctorProfile, slots) -> None:
    """Replace the doctor's availability from today on with the given morning/evening flags.

    Refuses to remove a session that already has bookings.
    """
    if not slots or not isinstance(slots, list):
        raise BadRequest("No slots data provided.")

    now = utcnow()
    parsed = []
    for slot in slots:
        day = _parse_day(slot.get("date")) if isinstance(slot, dict) else None
        if day is None:
            continue  # v1 skipped malformed entries
        parsed.append((day, slot))

    for day, slot in parsed:
        for session in SESSIONS:
            if slot.get(session):
                continue
            start, end = _window(day, session)
            if end <= now:
                continue
            has_bookings = db.session.scalar(
                select(Appointment.id)
                .where(
                    Appointment.doctor_id == doctor.user_id,
                    Appointment.status == AppointmentStatus.BOOKED,
                    Appointment.starts_at >= start,
                    Appointment.starts_at < end,
                )
                .limit(1)
            )
            if has_bookings:
                raise BadRequest(
                    f"Cannot remove {day.isoformat()} {session}: slot already has bookings.",
                    code="session_has_bookings",
                )

    today_start = datetime.combine(now.date(), time(0, 0), tzinfo=UTC)
    db.session.execute(
        delete(AvailabilityBlock).where(
            AvailabilityBlock.doctor_id == doctor.user_id,
            AvailabilityBlock.starts_at >= today_start,
        )
    )
    for day, slot in parsed:
        for session in SESSIONS:
            start, end = _window(day, session)
            if slot.get(session) and start > now:
                db.session.add(
                    AvailabilityBlock(doctor_id=doctor.user_id, starts_at=start, ends_at=end)
                )
    db.session.commit()


def future_blocks(doctor: DoctorProfile) -> list[AvailabilityBlock]:
    return list(
        db.session.scalars(
            select(AvailabilityBlock)
            .where(
                AvailabilityBlock.doctor_id == doctor.user_id,
                AvailabilityBlock.starts_at > utcnow(),
            )
            .order_by(AvailabilityBlock.starts_at)
        )
    )
