from flask_jwt_extended import jwt_required
from flask_smorest import Blueprint

from app.api import API_PREFIX
from app.schemas.scheduling import DepartmentSchema, SlotQuerySchema, SlotSchema
from app.schemas.users import DoctorSchema
from app.services import directory

bp = Blueprint("directory", __name__, url_prefix=API_PREFIX, description="Departments and doctors")


@bp.get("/departments")
@jwt_required()
@bp.response(200, DepartmentSchema(many=True))
def list_departments():
    """Departments with their number of active doctors."""
    return directory.list_departments()


@bp.get("/departments/<int:department_id>/doctors")
@jwt_required()
@bp.response(200, DoctorSchema(many=True))
def department_doctors(department_id: int):
    """Active doctors in a department."""
    return directory.department_doctors(department_id)


@bp.get("/doctors/<int:doctor_id>")
@jwt_required()
@bp.response(200, DoctorSchema)
def get_doctor(doctor_id: int):
    return directory.get_doctor(doctor_id)


@bp.get("/doctors/<int:doctor_id>/slots")
@jwt_required()
@bp.arguments(SlotQuerySchema, location="query", as_kwargs=True)
@bp.response(200, SlotSchema(many=True))
def doctor_slots(doctor_id: int, from_=None, to=None):
    """Free slots in the doctor's availability blocks (default: next 14 days, max 31)."""
    return directory.open_slots(doctor_id, from_, to)
