"""Business rules. Views call exactly one service function per request.

Services take the acting user explicitly, raise app.errors.APIError subclasses, and
commit their own transaction.
"""

from app.errors import NotFound
from app.extensions import db


def get_or_404(model, ident, message: str | None = None):
    obj = db.session.get(model, ident)
    if obj is None:
        raise NotFound(message or f"{model.__name__} not found.")
    return obj
