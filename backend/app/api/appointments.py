from flask_jwt_extended import current_user
from flask_smorest import Blueprint

from app.api import API_PREFIX
from app.schemas.clinical import RecordInputSchema, RecordSchema
from app.schemas.scheduling import (
    AppointmentCreateSchema,
    AppointmentPage,
    AppointmentQuerySchema,
    AppointmentSchema,
)
from app.security import roles_required
from app.services import appointments

bp = Blueprint(
    "appointments",
    __name__,
    url_prefix=f"{API_PREFIX}/appointments",
    description="Booking, cancellation, records and completion",
)


@bp.post("")
@roles_required("patient")
@bp.arguments(AppointmentCreateSchema)
@bp.response(201, AppointmentSchema)
def book(data):
    """Book one of a doctor's free slots."""
    return appointments.book(current_user, data["doctor_id"], data["starts_at"], data["visit_type"])


@bp.get("")
@roles_required("patient", "doctor", "admin")
@bp.arguments(AppointmentQuerySchema, location="query")
@bp.response(200, AppointmentPage)
def list_appointments(query):
    """Patients and doctors see their own appointments; admins see all (without records)."""
    return appointments.list_for(
        current_user,
        status=query.get("status"),
        from_=query.get("from_"),
        to=query.get("to"),
        page=query["page"],
        per_page=query["per_page"],
    )


@bp.post("/<int:appointment_id>/cancel")
@roles_required("patient")
@bp.response(200, AppointmentSchema)
def cancel(appointment_id: int):
    """Cancel your own booked appointment, up to the cancellation cut-off."""
    return appointments.cancel(current_user, appointment_id)


@bp.put("/<int:appointment_id>/record")
@roles_required("doctor")
@bp.arguments(RecordInputSchema)
@bp.response(200, RecordSchema)
@bp.alt_response(201, schema=RecordSchema, description="Record created")
def save_record(data, appointment_id: int):
    """Create or replace the medical record of your own booked appointment."""
    record, created = appointments.save_record(current_user, appointment_id, data)
    return record, 201 if created else 200


@bp.get("/<int:appointment_id>/record")
@roles_required("patient", "doctor")
@bp.response(200, RecordSchema)
def get_record(appointment_id: int):
    """The record of an appointment, for its patient or a treating doctor."""
    return appointments.get_record(current_user, appointment_id)


@bp.post("/<int:appointment_id>/complete")
@roles_required("doctor")
@bp.response(200, AppointmentSchema)
def complete(appointment_id: int):
    """Mark your own appointment completed. It needs a record first."""
    return appointments.complete(current_user, appointment_id)
