import io
import re

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import current_user, jwt_required

from app.api import json_body
from app.schemas import v1
from app.security import roles_required
from app.services import appointments, directory, history, users

bp = Blueprint("patients", __name__)


def _csv_download(content: bytes, filename: str):
    return send_file(
        io.BytesIO(content), mimetype="text/csv", as_attachment=True, download_name=filename
    )


@bp.get("/patient/dashboard")
@roles_required("patient")
def dashboard():
    upcoming, completed_count = appointments.patient_dashboard(current_user)
    return jsonify(
        {
            "departments": [v1.department(d) for d in directory.list_departments()],
            "upcomingAppointments": [v1.appointment(a) for a in upcoming],
            "historyCount": completed_count,
        }
    )


@bp.put("/patient/profile")
@roles_required("patient")
def update_profile():
    user = users.update_patient_profile(current_user, json_body())
    return jsonify({"message": "Profile updated successfully", "user": v1.user(user)})


@bp.post("/patient/export-history")
@roles_required("patient")
def export_own_history():
    content = history.export_history(
        current_user, current_user.id, json_body().get("treatment_filter")
    )
    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", current_user.full_name).strip("_") or "patient"
    return _csv_download(content, f"{safe_name}_treatment_history.csv")


@bp.get("/patients/<int:patient_id>/history")
@jwt_required()
def patient_history(patient_id: int):
    return jsonify([v1.appointment(a) for a in history.patient_history(current_user, patient_id)])


@bp.get("/patients/<int:patient_id>/export-history")
@roles_required("doctor", "patient")
def export_patient_history(patient_id: int):
    content = history.export_history(current_user, patient_id, request.args.get("visit_type"))
    return _csv_download(content, f"patient_{patient_id}_treatment_history.csv")
