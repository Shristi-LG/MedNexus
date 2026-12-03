from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.schemas import v1
from app.services import directory
from app.utils import isoformat_z

bp = Blueprint("directory", __name__)


@bp.get("/departments")
@jwt_required()
def list_departments():
    return jsonify([v1.department(d) for d in directory.list_departments()])


@bp.get("/departments/<int:department_id>/doctors")
@jwt_required()
def department_doctors(department_id: int):
    department, doctors = directory.department_with_doctors(department_id)
    return jsonify(
        {"doctors": [v1.doctor(d) for d in doctors], "department": v1.department(department)}
    )


@bp.get("/doctors/<int:doctor_id>/availability")
@jwt_required()
def doctor_slots(doctor_id: int):
    return jsonify([{"time": isoformat_z(s)} for s in directory.open_slots(doctor_id)])
