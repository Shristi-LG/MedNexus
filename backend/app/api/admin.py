from flask_smorest import Blueprint

from app.api import API_PREFIX
from app.schemas.clinical import AuditLogPage, AuditQuerySchema
from app.schemas.scheduling import (
    DepartmentCreateSchema,
    DepartmentSchema,
    DepartmentUpdateSchema,
)
from app.schemas.users import (
    AdminUserPage,
    AdminUserSchema,
    AdminUserUpdateSchema,
    BlacklistSchema,
    DoctorCreateSchema,
    StatsSchema,
    UserQuerySchema,
)
from app.security import roles_required
from app.services import audit_log, departments, users

bp = Blueprint(
    "admin",
    __name__,
    url_prefix=f"{API_PREFIX}/admin",
    description="Hospital administration (no clinical data)",
)


@bp.get("/stats")
@roles_required("admin")
@bp.response(200, StatsSchema)
def stats():
    return users.stats()


@bp.post("/departments")
@roles_required("admin")
@bp.arguments(DepartmentCreateSchema)
@bp.response(201, DepartmentSchema)
def create_department(data):
    return departments.create(data)


@bp.patch("/departments/<int:department_id>")
@roles_required("admin")
@bp.arguments(DepartmentUpdateSchema)
@bp.response(200, DepartmentSchema)
def update_department(data, department_id: int):
    return departments.update(department_id, data)


@bp.post("/doctors")
@roles_required("admin")
@bp.arguments(DoctorCreateSchema)
@bp.response(201, AdminUserSchema)
def create_doctor(data):
    return users.create_doctor(data)


@bp.get("/users")
@roles_required("admin")
@bp.arguments(UserQuerySchema, location="query")
@bp.response(200, AdminUserPage)
def list_users(query):
    """Search doctors and patients by name or email."""
    return users.search_users(**query)


@bp.patch("/users/<int:user_id>")
@roles_required("admin")
@bp.arguments(AdminUserUpdateSchema)
@bp.response(200, AdminUserSchema)
def update_user(data, user_id: int):
    return users.update_user(user_id, data)


@bp.post("/users/<int:user_id>/blacklist")
@roles_required("admin")
@bp.arguments(BlacklistSchema)
@bp.response(200, AdminUserSchema)
def blacklist(data, user_id: int):
    """Block or unblock sign-in. Takes effect on the user's next request."""
    return users.set_blacklisted(user_id, data["blacklisted"])


@bp.post("/users/<int:user_id>/deactivate")
@roles_required("admin")
@bp.response(200, AdminUserSchema)
def deactivate(user_id: int):
    """Soft delete: the account is disabled, its appointments and records are kept."""
    return users.deactivate_user(user_id)


@bp.get("/audit-logs")
@roles_required("admin")
@bp.arguments(AuditQuerySchema, location="query")
@bp.response(200, AuditLogPage)
def audit_logs(query):
    return audit_log.search(query)
