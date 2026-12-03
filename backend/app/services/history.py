"""Treatment history and CSV export (v1 access rules; Milestone 2 adds policies + audit)."""

import csv
import io

from sqlalchemy import select

from app.errors import Forbidden, NotFound
from app.extensions import db
from app.models import Appointment, AppointmentStatus, Role, User
from app.utils import csv_safe, isoformat_z


def _completed(patient_id: int, newest_first: bool = False):
    order = Appointment.starts_at.desc() if newest_first else Appointment.starts_at.asc()
    return (
        select(Appointment)
        .where(
            Appointment.patient_id == patient_id,
            Appointment.status == AppointmentStatus.COMPLETED,
        )
        .order_by(order)
    )


def patient_history(user: User, patient_id: int) -> list[Appointment]:
    if user.role == Role.PATIENT and user.id != patient_id:
        raise Forbidden("Cannot view other patient records.")
    return list(db.session.scalars(_completed(patient_id, newest_first=True)))


def _to_csv(header: list[str], rows) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    for row in rows:
        writer.writerow([csv_safe(cell) for cell in row])
    return buffer.getvalue().encode()


def _prescription(appt: Appointment) -> dict:
    return appt.prescription if isinstance(appt.prescription, dict) else {}


def export_for_staff(user: User, patient_id: int) -> bytes:
    """CSV of a patient's completed visits, for an admin or a doctor who has seen them."""
    if user.role == Role.DOCTOR:
        if user.doctor_profile is None:
            raise NotFound("Doctor profile not found.")
        seen = db.session.scalar(
            select(Appointment.id)
            .where(Appointment.doctor_id == user.id, Appointment.patient_id == patient_id)
            .limit(1)
        )
        if not seen:
            raise Forbidden("You have not consulted this patient.")
    elif user.role != Role.ADMIN:
        raise Forbidden()

    history = list(db.session.scalars(_completed(patient_id)))
    if not history:
        raise NotFound("No history to export.")
    header = [
        "Appointment ID",
        "Date",
        "Doctor",
        "Department",
        "Diagnosis",
        "Treatment Notes",
        "Prescription",
    ]
    rows = (
        [
            a.id,
            a.starts_at.strftime("%Y-%m-%d %H:%M"),
            a.doctor.user.full_name,
            a.doctor.department.name,
            a.diagnosis,
            a.treatment_notes,
            _prescription(a).get("prescription_text", ""),
        ]
        for a in history
    )
    return _to_csv(header, rows)


def export_own(patient: User, visit_type: str | None = None) -> bytes:
    query = _completed(patient.id)
    if visit_type:
        query = query.where(Appointment.prescription["visit_type"].astext == visit_type)
    history = list(db.session.scalars(query))
    if not history:
        raise NotFound("No history to export for these filters.")
    header = [
        "Appointment ID",
        "Date",
        "Doctor",
        "Department",
        "Visit Type",
        "Test Done",
        "Diagnosis",
        "Prescription Notes",
        "Medicines",
    ]
    rows = []
    for a in history:
        p = _prescription(a)
        medicines = p.get("medicines") or []
        rows.append(
            [
                a.id,
                isoformat_z(a.starts_at),
                a.doctor.user.full_name,
                a.doctor.department.name,
                p.get("visit_type", ""),
                p.get("test_done", ""),
                a.diagnosis,
                p.get("prescription_text", ""),
                "; ".join(map(str, medicines)) if isinstance(medicines, list) else str(medicines),
            ]
        )
    return _to_csv(header, rows)
