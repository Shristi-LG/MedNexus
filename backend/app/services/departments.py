from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.audit import audit
from app.errors import NameTaken
from app.extensions import db
from app.models import Department
from app.services import get_or_404


def _name_taken(name: str, exclude_id: int | None = None) -> bool:
    query = select(Department.id).where(func.lower(Department.name) == name.lower())
    if exclude_id is not None:
        query = query.where(Department.id != exclude_id)
    return db.session.scalar(query) is not None


def _commit() -> None:
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise NameTaken() from None


def create(data: dict) -> Department:
    if _name_taken(data["name"]):
        raise NameTaken()
    department = Department(name=data["name"], description=data.get("description"))
    db.session.add(department)
    db.session.flush()
    audit("department.create", "department", department.id)
    _commit()
    return department


def update(department_id: int, data: dict) -> Department:
    department = get_or_404(Department, department_id, "Department not found.")
    if "name" in data and _name_taken(data["name"], exclude_id=department.id):
        raise NameTaken()
    changed = [k for k, v in data.items() if getattr(department, k) != v]
    for key, value in data.items():
        setattr(department, key, value)
    if changed:
        audit("department.update", "department", department.id, details={"fields": changed})
    _commit()
    return department
