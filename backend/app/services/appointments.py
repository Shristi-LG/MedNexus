"""Booking, cancelling and completing appointments, and their medical records."""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.audit import audit
from app.errors import Conflict, NotFound, PatientBusy, SlotTaken, ValidationFailed
from app.extensions import db
from app.models import (
    Appointment,
    AppointmentStatus,
    AvailabilityBlock,
    MedicalRecord,
    PrescriptionItem,
    Role,
    User,
    VisitType,
    utcnow,
)
from app.policies import can_cancel, can_edit_appointment, can_view_patient
from app.policies.enforce import enforce
from app.services import constraint_name, get_or_404, paginate, to_utc
from app.services.directory import get_doctor


def _overlapping(column, value: int, starts_at: datetime, ends_at: datetime):
    return (
        select(Appointment.id)
        .where(
            column == value,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.starts_at < ends_at,
            Appointment.ends_at > starts_at,
        )
        .limit(1)
    )


def book(patient: User, doctor_id: int, starts_at: datetime, visit_type: VisitType) -> Appointment:
    """Book one slot. Runs in one transaction: lock the availability block, check the slot,
    insert. Two concurrent bookings can both pass the checks; the exclusion constraints let
    only one insert succeed and the other becomes 409 slot_taken."""
    doctor = get_doctor(doctor_id)
    starts_at = to_utc(starts_at)
    length = timedelta(minutes=doctor.slot_minutes)
    ends_at = starts_at + length

    if starts_at <= utcnow():
        raise ValidationFailed(
            "This slot is in the past.",
            code="slot_in_past",
            details={"starts_at": ["In the past."]},
        )

    # FOR SHARE: the doctor cannot delete this block until the booking commits.
    block = db.session.scalar(
        select(AvailabilityBlock)
        .where(
            AvailabilityBlock.doctor_id == doctor.user_id,
            AvailabilityBlock.starts_at <= starts_at,
            AvailabilityBlock.ends_at >= ends_at,
        )
        .with_for_update(read=True)
    )
    if block is None or (starts_at - block.starts_at) % length:
        raise Conflict("The doctor is not available at this time.", code="slot_unavailable")
    if db.session.scalar(_overlapping(Appointment.doctor_id, doctor.user_id, starts_at, ends_at)):
        raise SlotTaken()
    if db.session.scalar(_overlapping(Appointment.patient_id, patient.id, starts_at, ends_at)):
        raise PatientBusy()

    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.user_id,
        starts_at=starts_at,
        ends_at=ends_at,
        visit_type=visit_type,
    )
    db.session.add(appt)
    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        if constraint_name(exc) == "ex_appointments_patient_no_overlap":
            raise PatientBusy() from None
        if constraint_name(exc) == "ex_appointments_doctor_no_overlap":
            raise SlotTaken() from None
        raise
    audit("appointment.book", "appointment", appt.id, patient.id)
    db.session.commit()
    return appt


def list_for(user: User, status=None, from_=None, to=None, page=1, per_page=20) -> dict:
    """Patients and doctors see their own appointments; admins see all (no clinical data)."""
    query = select(Appointment).options(
        selectinload(Appointment.record),
        selectinload(Appointment.patient),
        selectinload(Appointment.doctor),
    )
    if user.role == Role.PATIENT:
        query = query.where(Appointment.patient_id == user.id)
    elif user.role == Role.DOCTOR:
        query = query.where(Appointment.doctor_id == user.id)
    if status is not None:
        query = query.where(Appointment.status == status)
    if from_ is not None:
        query = query.where(Appointment.starts_at >= to_utc(from_))
    if to is not None:
        query = query.where(Appointment.starts_at < to_utc(to))
    return paginate(query.order_by(Appointment.starts_at, Appointment.id), page, per_page)


def cancel(user: User, appointment_id: int) -> Appointment:
    appt = get_or_404(Appointment, appointment_id, "Appointment not found.")
    enforce(can_cancel(user, appt), "appointment.cancel", "appointment", appt.id, appt.patient_id)
    appt.status = AppointmentStatus.CANCELLED
    appt.cancelled_at = utcnow()
    audit("appointment.cancel", "appointment", appt.id, appt.patient_id)
    db.session.commit()
    return appt


def complete(doctor_user: User, appointment_id: int) -> Appointment:
    appt = get_or_404(Appointment, appointment_id, "Appointment not found.")
    enforce(
        can_edit_appointment(doctor_user, appt),
        "appointment.complete",
        "appointment",
        appt.id,
        appt.patient_id,
    )
    if appt.record is None:
        raise Conflict(
            "Record a diagnosis before completing the appointment.", code="record_required"
        )
    appt.status = AppointmentStatus.COMPLETED
    appt.completed_at = utcnow()
    audit("appointment.complete", "appointment", appt.id, appt.patient_id)
    db.session.commit()
    return appt


def get_record(user: User, appointment_id: int) -> MedicalRecord:
    appt = get_or_404(Appointment, appointment_id, "Appointment not found.")
    enforce(
        can_view_patient(user, appt.patient_id),
        "record.view",
        "appointment",
        appt.id,
        appt.patient_id,
    )
    if appt.record is None:
        raise NotFound("This appointment has no record yet.")
    audit("record.view", "medical_record", appt.record.id, appt.patient_id)
    db.session.commit()
    return appt.record


def _item_tuple(item) -> tuple:
    get = item.get if isinstance(item, dict) else lambda k: getattr(item, k)
    fields = ("medicine", "dosage", "frequency", "duration_days", "instructions")
    return tuple(get(f) for f in fields)


def save_record(doctor_user: User, appointment_id: int, data: dict) -> tuple[MedicalRecord, bool]:
    """Create or replace the visit's record. Returns (record, created)."""
    appt = get_or_404(Appointment, appointment_id, "Appointment not found.")
    enforce(
        can_edit_appointment(doctor_user, appt),
        "record.update",
        "appointment",
        appt.id,
        appt.patient_id,
    )
    items = data.get("prescription_items") or []
    record = appt.record
    created = record is None
    if created:
        record = MedicalRecord(appointment=appt, created_by=doctor_user.id, diagnosis="")
        db.session.add(record)

    changed = []
    for field in ("diagnosis", "treatment_notes"):
        if field in data and getattr(record, field) != data[field]:
            setattr(record, field, data[field])
            changed.append(field)
    if [_item_tuple(i) for i in record.prescription_items] != [_item_tuple(i) for i in items]:
        record.prescription_items = [PrescriptionItem(**item) for item in items]
        changed.append("prescription_items")

    db.session.flush()
    # Field names only: clinical text never goes into the audit log.
    action = "record.create" if created else "record.update"
    audit(action, "medical_record", record.id, appt.patient_id, {"fields": changed})
    db.session.commit()
    return record, created
