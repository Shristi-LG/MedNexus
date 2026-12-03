"""Treatment history and CSV export. Every read is policy-checked and audited."""

import csv
import io

from sqlalchemy import select

from app.audit import audit
from app.extensions import db
from app.models import Appointment, AppointmentStatus, User
from app.policies import can_view_patient
from app.policies.enforce import enforce
from app.utils import csv_safe, isoformat_z


def _completed(patient_id: int, visit_type: str | None = None, newest_first: bool = False):
    order = Appointment.starts_at.desc() if newest_first else Appointment.starts_at.asc()
    query = select(Appointment).where(
        Appointment.patient_id == patient_id,
        Appointment.status == AppointmentStatus.COMPLETED,
    )
    if visit_type:
        query = query.where(Appointment.prescription["visit_type"].astext == visit_type)
    return query.order_by(order)


def patient_history(user: User, patient_id: int) -> list[Appointment]:
    enforce(can_view_patient(user, patient_id), "history.view", "patient", patient_id, patient_id)
    records = list(db.session.scalars(_completed(patient_id, newest_first=True)))
    audit("history.view", "patient", patient_id, patient_id, {"records": len(records)})
    db.session.commit()
    return records


def _prescription(appt: Appointment) -> dict:
    return appt.prescription if isinstance(appt.prescription, dict) else {}


def _medicines(p: dict) -> str:
    medicines = p.get("medicines") or []
    return "; ".join(map(str, medicines)) if isinstance(medicines, list) else str(medicines)


HEADER = [
    "Appointment ID",
    "Date",
    "Doctor",
    "Department",
    "Visit Type",
    "Test Done",
    "Diagnosis",
    "Treatment Notes",
    "Prescription Notes",
    "Medicines",
]


def export_history(user: User, patient_id: int, visit_type: str | None = None) -> bytes:
    """CSV of a patient's completed visits, for the patient or a doctor treating them.

    An empty history still returns a CSV with just the header row.
    """
    enforce(can_view_patient(user, patient_id), "history.export", "patient", patient_id, patient_id)
    history = list(db.session.scalars(_completed(patient_id, visit_type)))

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADER)
    for a in history:
        p = _prescription(a)
        row = [
            a.id,
            isoformat_z(a.starts_at),
            a.doctor.user.full_name,
            a.doctor.department.name,
            p.get("visit_type", ""),
            p.get("test_done", ""),
            a.diagnosis,
            a.treatment_notes,
            p.get("prescription_text", ""),
            _medicines(p),
        ]
        writer.writerow([csv_safe(cell) for cell in row])

    audit(
        "history.export",
        "patient",
        patient_id,
        patient_id,
        {"records": len(history), "visit_type": visit_type or None},
    )
    db.session.commit()
    return buffer.getvalue().encode()
