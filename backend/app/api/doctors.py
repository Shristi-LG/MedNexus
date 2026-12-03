from flask_jwt_extended import current_user
from flask_smorest import Blueprint

from app.api import API_PREFIX
from app.schemas.scheduling import BlockCreateSchema, BlockSchema
from app.schemas.users import DoctorSchema, DoctorUpdateSchema
from app.security import roles_required
from app.services import availability, users

bp = Blueprint(
    "doctors",
    __name__,
    url_prefix=f"{API_PREFIX}/doctors/me",
    description="A doctor's own profile and availability",
)


@bp.patch("")
@roles_required("doctor")
@bp.arguments(DoctorUpdateSchema)
@bp.response(200, DoctorSchema)
def update_me(data):
    return users.update_doctor(current_user, data)


@bp.get("/availability")
@roles_required("doctor")
@bp.response(200, BlockSchema(many=True))
def list_blocks():
    """Your current and future availability blocks."""
    return availability.list_blocks(current_user)


@bp.post("/availability")
@roles_required("doctor")
@bp.arguments(BlockCreateSchema)
@bp.response(201, BlockSchema)
def add_block(data):
    """Add an availability block; it is split into slots of your slot length."""
    return availability.add_block(current_user, data["starts_at"], data["ends_at"])


@bp.delete("/availability/<int:block_id>")
@roles_required("doctor")
@bp.response(204)
def delete_block(block_id: int):
    """Remove a future block that has no bookings."""
    availability.delete_block(current_user, block_id)
