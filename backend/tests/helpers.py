from sqlalchemy import select

from app.extensions import db
from app.models import AuditLog


def audit_entries(**filters) -> list[AuditLog]:
    query = select(AuditLog).order_by(AuditLog.id)
    for name, value in filters.items():
        query = query.where(getattr(AuditLog, name) == value)
    return list(db.session.scalars(query))
