from flask import Blueprint, jsonify
from flask_jwt_extended import current_user

from app.api import json_body
from app.schemas import v1
from app.security import roles_required
from app.services import appointments, availability, users

bp = Blueprint("doctors", __name__)


@bp.get("/doctor/dashboard")
@roles_required("doctor")
def dashboard():
    doctor, upcoming, patients = appointments.doctor_dashboard(current_user)
    return jsonify(
        {
            "upcomingAppointments": [v1.appointment(a) for a in upcoming],
            "assignedPatients": [v1.user(p) for p in patients],
            "doctorInfo": v1.doctor(doctor),
        }
    )


@bp.put("/doctor/profile")
@roles_required("doctor")
def update_profile():
    doctor = users.update_doctor_profile(current_user, json_body())
    return jsonify({"message": "Profile updated successfully", "doctorInfo": v1.doctor(doctor)})


@bp.post("/doctor/availability")
@roles_required("doctor")
def set_availability():
    doctor = appointments.doctor_profile_of(current_user)
    availability.replace_future_availability(doctor, json_body().get("slots"))
    return jsonify({"message": "Availability updated successfully"})


@bp.get("/doctor/availability/blocks")
@roles_required("doctor")
def own_blocks():
    doctor = appointments.doctor_profile_of(current_user)
    return jsonify([v1.availability_block(b) for b in availability.future_blocks(doctor)])
