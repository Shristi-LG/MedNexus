"""Business rules. Views call exactly one service function per request.

Services take the acting user explicitly, raise app.errors.APIError subclasses, and
commit their own transaction.
"""

from datetime import UTC, datetime

from sqlalchemy import Select, func, select

from app.errors import NotFound
from app.extensions import db


def get_or_404(model, ident, message: str | None = None):
    obj = db.session.get(model, ident)
    if obj is None:
        raise NotFound(message or f"{model.__name__} not found.")
    return obj


def paginate(query: Select, page: int, per_page: int) -> dict:
    total = db.session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = list(db.session.scalars(query.limit(per_page).offset((page - 1) * per_page)))
    return {"items": items, "page": page, "per_page": per_page, "total": total or 0}


def to_utc(value: datetime | None) -> datetime | None:
    return value.astimezone(UTC) if value is not None else None


def constraint_name(error) -> str | None:
    """Name of the constraint behind an IntegrityError (psycopg 3)."""
    diag = getattr(getattr(error, "orig", None), "diag", None)
    return getattr(diag, "constraint_name", None)


def like_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
