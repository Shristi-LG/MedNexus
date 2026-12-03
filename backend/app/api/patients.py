import uuid

from flask import Response
from flask_jwt_extended import current_user
from flask_smorest import Blueprint

from app.api import API_PREFIX
from app.schemas.clinical import (
    ExportJobSchema,
    ExportRequestSchema,
    HistoryPage,
    HistoryQuerySchema,
)
from app.schemas.users import PatientSchema, PatientUpdateSchema
from app.security import roles_required
from app.services import exports, history, users

bp = Blueprint(
    "patients", __name__, url_prefix=API_PREFIX, description="Patient profile, history and exports"
)


@bp.get("/patients/me")
@roles_required("patient")
@bp.response(200, PatientSchema)
def get_me():
    return current_user


@bp.patch("/patients/me")
@roles_required("patient")
@bp.arguments(PatientUpdateSchema)
@bp.response(200, PatientSchema)
def update_me(data):
    return users.update_patient(current_user, data)


@bp.get("/patients/<int:patient_id>/history")
@roles_required("patient", "doctor")
@bp.arguments(HistoryQuerySchema, location="query")
@bp.response(200, HistoryPage)
def patient_history(query, patient_id: int):
    """Completed visits with their records. Every read is audited."""
    return history.patient_history(
        current_user, patient_id, query.get("visit_type"), query["page"], query["per_page"]
    )


@bp.post("/patients/<int:patient_id>/history/export")
@roles_required("patient", "doctor")
@bp.arguments(ExportRequestSchema)
@bp.response(202, ExportJobSchema)
def request_export(data, patient_id: int):
    """Start a CSV export of the history. Poll the job, then download it."""
    return exports.request_export(current_user, patient_id, data.get("visit_type"))


@bp.get("/exports/<uuid:job_id>")
@roles_required("patient", "doctor")
@bp.response(200, ExportJobSchema)
def export_status(job_id: uuid.UUID):
    return exports.get_job(current_user, job_id)


@bp.get("/exports/<uuid:job_id>/download")
@roles_required("patient", "doctor")
@bp.doc(responses={"200": {"description": "CSV file", "content": {"text/csv": {}}}})
def export_download(job_id: uuid.UUID):
    """Download a finished export (available for 24 hours)."""
    content, filename = exports.download(current_user, job_id)
    return Response(
        content,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
