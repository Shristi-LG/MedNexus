"""CSV exports of a patient's history.

A request creates an export_jobs row and runs the job; the file is kept for 24 hours and
only the requester can fetch it. The job runs inline for now; Milestone 5 hands
run_export() to a Celery worker without changing the API.
"""

import csv
import io
import logging
import uuid
from datetime import timedelta

from app.audit import audit
from app.errors import APIError, Conflict, NotFound
from app.extensions import db
from app.models import ExportJob, ExportStatus, User, VisitType, utcnow
from app.policies import can_view_patient
from app.policies.enforce import enforce
from app.services.history import completed_visits
from app.utils import csv_safe

log = logging.getLogger(__name__)

EXPORT_TTL = timedelta(hours=24)
HEADER = [
    "Appointment ID",
    "Date (UTC)",
    "Doctor",
    "Department",
    "Visit Type",
    "Diagnosis",
    "Treatment Notes",
    "Prescription",
]


class Gone(APIError):
    status_code = 410
    code = "export_expired"
    message = "This export has expired; request a new one."


def _prescription_text(record) -> str:
    parts = []
    for item in record.prescription_items:
        text = " ".join(p for p in (item.medicine, item.dosage, item.frequency) if p)
        if item.duration_days:
            text += f" for {item.duration_days} days"
        if item.instructions:
            text += f" ({item.instructions})"
        parts.append(text)
    return "; ".join(parts)


def build_csv(patient_id: int, visit_type: VisitType | None) -> tuple[str, int]:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADER)
    count = 0
    for appt in db.session.scalars(completed_visits(patient_id, visit_type)):
        record = appt.record
        row = [
            appt.id,
            appt.starts_at.strftime("%Y-%m-%d %H:%M"),
            appt.doctor.user.full_name,
            appt.doctor.department.name,
            appt.visit_type.value,
            record.diagnosis if record else "",
            record.treatment_notes if record else "",
            _prescription_text(record) if record else "",
        ]
        writer.writerow([csv_safe(cell) for cell in row])
        count += 1
    return buffer.getvalue(), count


def request_export(user: User, patient_id: int, visit_type: VisitType | None) -> ExportJob:
    enforce(can_view_patient(user, patient_id), "history.export", "patient", patient_id, patient_id)
    job = ExportJob(requested_by=user.id, patient_id=patient_id, visit_type=visit_type)
    db.session.add(job)
    db.session.commit()
    run_export(job.id)
    return job


def run_export(job_id: uuid.UUID) -> None:
    """Build the CSV for a job. Safe to run twice: a finished job is left alone."""
    job = db.session.get(ExportJob, job_id)
    if job is None or job.status == ExportStatus.DONE:
        return
    job.status = ExportStatus.RUNNING
    db.session.commit()
    try:
        content, count = build_csv(job.patient_id, job.visit_type)
        job.content, job.row_count = content, count
        job.status = ExportStatus.DONE
        job.completed_at = utcnow()
        job.expires_at = job.completed_at + EXPORT_TTL
        audit(
            "history.export",
            "patient",
            job.patient_id,
            job.patient_id,
            {"job_id": str(job.id), "records": count, "visit_type": job.visit_type},
            actor=db.session.get(User, job.requested_by),
        )
        db.session.commit()
    except Exception:
        log.exception("Export %s failed", job_id)
        db.session.rollback()
        job = db.session.get(ExportJob, job_id)
        job.status = ExportStatus.FAILED
        job.error = "The export could not be generated."
        db.session.commit()


def get_job(user: User, job_id: uuid.UUID) -> ExportJob:
    job = db.session.get(ExportJob, job_id)
    if job is None or job.requested_by != user.id:
        raise NotFound("Export not found.")
    return job


def download(user: User, job_id: uuid.UUID) -> tuple[str, str]:
    job = get_job(user, job_id)
    if job.status != ExportStatus.DONE:
        raise Conflict("The export is not ready yet.", code="export_not_ready")
    if job.expires_at <= utcnow():
        raise Gone()
    audit("history.download", "export", None, job.patient_id, {"job_id": str(job.id)})
    db.session.commit()
    return job.content, f"patient_{job.patient_id}_history_{job.created_at:%Y%m%d}.csv"
