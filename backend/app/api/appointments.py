from flask import Blueprint, jsonify
from flask_jwt_extended import current_user, jwt_required

from app.api import json_body
from app.schemas import v1
from app.security import roles_required
from app.services import appointments

bp = Blueprint("appointments", __name__)


@bp.post("/appointments")
@roles_required("patient")
def book():
    data = json_body()
    appt = appointments.book(current_user, data.get("doctor_id"), data.get("datetime"))
    return jsonify(
        {"message": "Appointment booked successfully!", "appointment": v1.appointment(appt)}
    ), 201


@bp.put("/appointments/<int:appointment_id>/cancel")
@jwt_required()
def cancel(appointment_id: int):
    appointments.cancel(current_user, appointment_id)
    return jsonify({"message": "Appointment cancelled"})


@bp.put("/appointments/<int:appointment_id>/complete")
@roles_required("doctor")
def complete(appointment_id: int):
    appointments.complete(current_user, appointment_id)
    return jsonify({"message": "Appointment marked as complete"})


@bp.put("/appointments/<int:appointment_id>/history")
@roles_required("doctor")
def update_record(appointment_id: int):
    appt = appointments.update_record(current_user, appointment_id, json_body())
    return jsonify({"message": "History updated", "appointment": v1.appointment(appt)})
