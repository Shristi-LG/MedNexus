"""A doctor's own availability blocks."""

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.errors import Conflict, NotFound, ValidationFailed
from app.extensions import db
from app.models import Appointment, AppointmentStatus, AvailabilityBlock, User, utcnow
from app.services import constraint_name, to_utc

MAX_BLOCK = timedelta(hours=16)


def _doctor(user: User):
    if user.doctor_profile is None:
        raise NotFound("Doctor profile not found.")
    return user.doctor_profile


def _booked_count(block: AvailabilityBlock) -> int:
    return db.session.scalar(
        select(func.count()).where(
            Appointment.doctor_id == block.doctor_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.starts_at < block.ends_at,
            Appointment.ends_at > block.starts_at,
        )
    )


def list_blocks(user: User) -> list[dict]:
    doctor = _doctor(user)
    blocks = db.session.scalars(
        select(AvailabilityBlock)
        .where(AvailabilityBlock.doctor_id == doctor.user_id, AvailabilityBlock.ends_at > utcnow())
        .order_by(AvailabilityBlock.starts_at)
    )
    return [
        {"id": b.id, "starts_at": b.starts_at, "ends_at": b.ends_at, "booked": _booked_count(b)}
        for b in blocks
    ]


def add_block(user: User, starts_at: datetime, ends_at: datetime) -> dict:
    doctor = _doctor(user)
    starts_at, ends_at = to_utc(starts_at), to_utc(ends_at)
    errors = {}
    if starts_at.second or starts_at.microsecond or ends_at.second or ends_at.microsecond:
        errors["starts_at"] = ["Times must be whole minutes."]
    if starts_at < utcnow():
        errors["starts_at"] = ["Availability cannot start in the past."]
    if ends_at - starts_at < timedelta(minutes=doctor.slot_minutes):
        errors["ends_at"] = [f"A block must fit at least one {doctor.slot_minutes}-minute slot."]
    elif ends_at - starts_at > MAX_BLOCK:
        errors["ends_at"] = ["A block can be at most 16 hours long."]
    if errors:
        raise ValidationFailed("The availability block is invalid.", details=errors)

    block = AvailabilityBlock(doctor_id=doctor.user_id, starts_at=starts_at, ends_at=ends_at)
    db.session.add(block)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        if constraint_name(exc) == "ex_availability_blocks_no_overlap":
            raise Conflict(
                "This block overlaps one you already have.", code="block_overlap"
            ) from None
        raise
    return {"id": block.id, "starts_at": block.starts_at, "ends_at": block.ends_at, "booked": 0}


def delete_block(user: User, block_id: int) -> None:
    doctor = _doctor(user)
    # FOR UPDATE: waits for in-flight bookings (which hold FOR SHARE on the block).
    block = db.session.scalar(
        select(AvailabilityBlock)
        .where(AvailabilityBlock.id == block_id, AvailabilityBlock.doctor_id == doctor.user_id)
        .with_for_update()
    )
    if block is None:
        raise NotFound("Availability block not found.")
    if block.ends_at <= utcnow():
        raise Conflict("Past availability cannot be removed.", code="block_in_past")
    if _booked_count(block):
        raise Conflict(
            "This block has booked appointments, so it cannot be removed.",
            code="block_has_bookings",
        )
    db.session.delete(block)
    db.session.commit()
