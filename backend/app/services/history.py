"""Treatment history: completed visits with their records. Every read is checked and audited."""

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.audit import audit
from app.extensions import db
from app.models import Appointment, AppointmentStatus, MedicalRecord, User, VisitType
from app.policies import can_view_patient
from app.policies.enforce import enforce
from app.services import paginate


def completed_visits(patient_id: int, visit_type: VisitType | None = None):
    query = (
        select(Appointment)
        .options(
            selectinload(Appointment.record).selectinload(MedicalRecord.prescription_items),
            selectinload(Appointment.doctor),
            selectinload(Appointment.patient),
        )
        .where(
            Appointment.patient_id == patient_id,
            Appointment.status == AppointmentStatus.COMPLETED,
        )
    )
    if visit_type is not None:
        query = query.where(Appointment.visit_type == visit_type)
    return query.order_by(Appointment.starts_at.desc(), Appointment.id.desc())


def patient_history(
    user: User, patient_id: int, visit_type: VisitType | None = None, page=1, per_page=20
) -> dict:
    enforce(can_view_patient(user, patient_id), "history.view", "patient", patient_id, patient_id)
    result = paginate(completed_visits(patient_id, visit_type), page, per_page)
    audit(
        "history.view",
        "patient",
        patient_id,
        patient_id,
        {"records": len(result["items"]), "visit_type": visit_type.value if visit_type else None},
    )
    db.session.commit()
    return result
