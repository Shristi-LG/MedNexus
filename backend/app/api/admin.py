from flask import Blueprint, jsonify

from app.api import json_body
from app.models import Role
from app.schemas import v1
from app.security import roles_required
from app.services import users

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
            "appointments": [v1.appointment(a) for a in data["appointments"]],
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
@roles_required("admin")
def update_user(user_id: int):
    user = users.update_user(user_id, json_body())
    body = (
        v1.doctor(user.doctor_profile)
        if user.role == Role.DOCTOR and user.doctor_profile
        else v1.user(user)
    )
    return jsonify({"message": "User updated", "user": body})


@bp.put("/admin/users/<int:user_id>/blacklist")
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


@bp.delete("/admin/users/<int:user_id>")
@roles_required("admin")
def delete_user(user_id: int):
    user = users.delete_user(user_id)
    return jsonify({"message": f"User {user.full_name} deleted"})
