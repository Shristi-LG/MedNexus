from flask import Blueprint, jsonify, request

from app.api import json_body
from app.models import Role
from app.schemas import v1
from app.security import roles_required
from app.services import audit_log, users

bp = Blueprint("admin", __name__)


@bp.get("/admin/dashboard")
@roles_required("admin")
def dashboard():
    data = users.admin_overview()
    return jsonify(
        {
            "stats": data["stats"],
            "doctors": [v1.doctor(d) for d in data["doctors"]],
            "patients": [v1.user(u) for u in data["patients"]],
            # Admins see scheduling data only, never clinical fields.
            "appointments": [v1.appointment_summary(a) for a in data["appointments"]],
            "departments": [v1.department(d) for d in data["departments"]],
        }
    )


@bp.post("/admin/doctors")
@roles_required("admin")
def create_doctor():
    data = json_body()
    doctor = users.create_doctor(
        data.get("name"), data.get("email"), data.get("password"), data.get("department_id")
    )
    return jsonify({"message": "Doctor created successfully", "doctor": v1.doctor(doctor)}), 201


@bp.put("/admin/users/<int:user_id>")
@bp.patch("/admin/users/<int:user_id>")
@roles_required("admin")
def update_user(user_id: int):
    user = users.update_user(user_id, json_body())
    if user.role == Role.DOCTOR and user.doctor_profile:
        body = v1.doctor(user.doctor_profile)
    else:
        body = v1.user(user)
    return jsonify({"message": "User updated", "user": body})


@bp.put("/admin/users/<int:user_id>/blacklist")
@bp.post("/admin/users/<int:user_id>/blacklist")
@roles_required("admin")
def blacklist_user(user_id: int):
    user = users.toggle_blacklist(user_id)
    state = "blacklisted" if user.is_blacklisted else "un-blacklisted"
    return jsonify(
        {
            "message": f"User {user.full_name} has been {state}",
            "user": v1.user(user),
            "is_blacklisted": user.is_blacklisted,
        }
    )


@bp.post("/admin/users/<int:user_id>/deactivate")
@bp.delete("/admin/users/<int:user_id>")  # v1 "delete" now deactivates; records are kept
@roles_required("admin")
def deactivate_user(user_id: int):
    user = users.deactivate_user(user_id)
    return jsonify({"message": f"User {user.full_name} deactivated", "user": v1.user(user)})


@bp.get("/admin/audit-logs")
@roles_required("admin")
def audit_logs():
    result = audit_log.search(request.args)
    return jsonify(
        {
            "items": [v1.audit_log(e, result["names"]) for e in result["items"]],
            "page": result["page"],
            "per_page": result["per_page"],
            "total": result["total"],
        }
    )
