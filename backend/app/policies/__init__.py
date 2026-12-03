"""Record-level access rules, one function per decision.

Policies only decide; they never raise or write. Services call them before acting and pass
a refusal to enforce(), which audits it (for access denials) and raises the HTTP error.
"""

from dataclasses import dataclass
from datetime import datetime

from flask import current_app
from sqlalchemy import select

from app.extensions import db
from app.models import Appointment, AppointmentStatus, Role, User, utcnow


@dataclass(frozen=True)
class Decision:
    allowed: bool
    status: int = 403
    code: str = "forbidden"
    message: str = "You are not allowed to do this."
    # Access denials are audited; business-rule refusals (wrong status, too late) are not.
    is_access_denial: bool = True

    def __bool__(self) -> bool:
        return self.allowed


ALLOW = Decision(True)


def _deny(message: str = "You are not allowed to do this.", **kwargs) -> Decision:
    return Decision(False, message=message, **kwargs)


def _not_found(what: str = "Appointment") -> Decision:
    return Decision(False, status=404, code="not_found", message=f"{what} not found.")


def _rule(code: str, message: str) -> Decision:
    return Decision(False, status=409, code=code, message=message, is_access_denial=False)


def doctor_treats_patient(doctor_id: int, patient_id: int) -> bool:
    """True if the doctor has at least one appointment with the patient that isn't cancelled."""
    return (
        db.session.scalar(
            select(Appointment.id)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.patient_id == patient_id,
                Appointment.status != AppointmentStatus.CANCELLED,
            )
            .limit(1)
        )
        is not None
    )


def can_view_patient(user: User, patient_id: int) -> Decision:
    """The patient themselves, or a doctor treating them. Admins see counts only."""
    if user.role == Role.PATIENT and user.id == patient_id:
        return ALLOW
    if user.role == Role.DOCTOR and doctor_treats_patient(user.id, patient_id):
        return ALLOW
    return _deny("You are not allowed to view this patient's records.")


def can_edit_appointment(user: User, appt: Appointment) -> Decision:
    """The appointment's own doctor, only while it is still booked."""
    if user.role != Role.DOCTOR or appt.doctor_id != user.id:
        return _not_found()
    if appt.status != AppointmentStatus.BOOKED:
        return _rule("appointment_closed", f"Appointment is already {appt.status.value}.")
    return ALLOW


def can_cancel(user: User, appt: Appointment, now: datetime | None = None) -> Decision:
    """The appointment's own patient, while booked and before the cancellation cut-off."""
    if user.role != Role.PATIENT or appt.patient_id != user.id:
        return _not_found()
    if appt.status != AppointmentStatus.BOOKED:
        return _rule("appointment_closed", f"Appointment is already {appt.status.value}.")
    cutoff = current_app.config["CANCELLATION_CUTOFF"]
    if appt.starts_at - (now or utcnow()) < cutoff:
        hours = int(cutoff.total_seconds() // 3600)
        return _rule(
            "cancellation_window_closed",
            f"Appointments can only be cancelled up to {hours} hours before they start.",
        )
    return ALLOW
