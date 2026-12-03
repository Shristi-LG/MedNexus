from sqlalchemy import select

from app.errors import BadRequest, Conflict, Forbidden, NotFound
from app.extensions import db
from app.models import (
    Appointment,
    AppointmentStatus,
    DoctorProfile,
    Role,
    User,
    utcnow,
)
from app.services import get_or_404
from app.services.directory import SLOT_LENGTH
from app.utils import parse_iso_datetime


def doctor_profile_of(user: User) -> DoctorProfile:
    if user.doctor_profile is None:
        raise NotFound("Doctor profile not found.")
    return user.doctor_profile


def _own_doctor_appointment(user: User, appointment_id: int) -> Appointment:
    doctor = doctor_profile_of(user)
    appt = get_or_404(Appointment, appointment_id, "Appointment not found.")
    if appt.doctor_id != doctor.user_id:
        raise Forbidden()
    return appt


def _require_booked(appt: Appointment) -> None:
    if appt.status != AppointmentStatus.BOOKED:
        raise Conflict(
            f"Appointment is already {appt.status.value}.", code="invalid_status_transition"
        )


def book(patient: User, doctor_id, starts_at_raw) -> Appointment:
    if not doctor_id or not starts_at_raw:
        raise BadRequest("Doctor ID and datetime are required.")
    try:
        doctor_id = int(doctor_id)
    except (TypeError, ValueError):
        raise BadRequest("Invalid doctor ID.") from None
    starts_at = parse_iso_datetime(starts_at_raw)
    get_or_404(DoctorProfile, doctor_id, "Doctor not found.")

    taken = db.session.scalar(
        select(Appointment.id).where(
            Appointment.doctor_id == doctor_id,
            Appointment.starts_at == starts_at,
            Appointment.status == AppointmentStatus.BOOKED,
        )
    )
    if taken:
        raise Conflict("This time slot is no longer available.", code="slot_taken")

    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor_id,
        starts_at=starts_at,
        ends_at=starts_at + SLOT_LENGTH,
        status=AppointmentStatus.BOOKED,
    )
    db.session.add(appt)
    db.session.commit()
    return appt


def cancel(user: User, appointment_id: int) -> Appointment:
    appt = get_or_404(Appointment, appointment_id, "Appointment not found.")
    # v1 rules; Milestone 2 narrows this to the patient, before the cut-off.
    allowed = (
        (user.role == Role.PATIENT and appt.patient_id == user.id)
        or (user.role == Role.DOCTOR and appt.doctor_id == user.id)
        or user.role == Role.ADMIN
    )
    if not allowed:
        raise Forbidden()
    _require_booked(appt)
    appt.status = AppointmentStatus.CANCELLED
    appt.cancelled_at = utcnow()
    db.session.commit()
    return appt


def complete(doctor_user: User, appointment_id: int) -> Appointment:
    appt = _own_doctor_appointment(doctor_user, appointment_id)
    _require_booked(appt)
    appt.status = AppointmentStatus.COMPLETED
    appt.completed_at = utcnow()
    db.session.commit()
    return appt


def update_record(doctor_user: User, appointment_id: int, data: dict) -> Appointment:
    appt = _own_doctor_appointment(doctor_user, appointment_id)
    medicines = data.get("medicines") or []
    if not isinstance(medicines, list):
        raise BadRequest("medicines must be a list.")
    appt.diagnosis = data.get("diagnosis")
    appt.treatment_notes = data.get("treatment_notes")
    appt.prescription = {
        "prescription_text": data.get("prescription") or "",
        "medicines": medicines,
        "visit_type": data.get("visit_type") or "",
        "test_done": data.get("test_done") or "",
    }
    db.session.commit()
    return appt


def doctor_dashboard(doctor_user: User) -> tuple[DoctorProfile, list[Appointment], list[User]]:
    doctor = doctor_profile_of(doctor_user)
    upcoming = db.session.scalars(
        select(Appointment)
        .where(
            Appointment.doctor_id == doctor.user_id,
            Appointment.status == AppointmentStatus.BOOKED,
        )
        .order_by(Appointment.starts_at)
    )
    patients = db.session.scalars(
        select(User)
        .where(
            User.id.in_(
                select(Appointment.patient_id).where(Appointment.doctor_id == doctor.user_id)
            )
        )
        .order_by(User.full_name)
    )
    return doctor, list(upcoming), list(patients)


def patient_dashboard(patient: User) -> tuple[list[Appointment], int]:
    upcoming = db.session.scalars(
        select(Appointment)
        .where(
            Appointment.patient_id == patient.id,
            Appointment.status == AppointmentStatus.BOOKED,
            Appointment.starts_at > utcnow(),
        )
        .order_by(Appointment.starts_at)
    )
    completed_count = db.session.scalar(
        select(db.func.count())
        .select_from(Appointment)
        .where(
            Appointment.patient_id == patient.id,
            Appointment.status == AppointmentStatus.COMPLETED,
        )
    )
    return list(upcoming), completed_count or 0
