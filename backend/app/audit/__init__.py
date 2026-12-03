"""Audit logging.

Services call audit() after an action succeeds, inside the same transaction, so the entry
commits or rolls back with the action. Denied access is recorded with deny(), which commits
the entry on its own because the request is about to fail.

Never put clinical text in `details`; record which fields changed, not their values.
"""

import re
import uuid
from typing import Any

from flask import Flask, g, has_request_context, request
from flask_jwt_extended import get_current_user

from app.extensions import db
from app.models import AuditLog, AuditOutcome, User

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def init_request_context(app: Flask) -> None:
    """Give every request an id (taken from X-Request-ID if well-formed) and echo it back."""

    @app.before_request
    def assign_request_id():
        incoming = request.headers.get("X-Request-ID", "")
        g.request_id = incoming if _REQUEST_ID_RE.match(incoming) else uuid.uuid4().hex

    @app.after_request
    def echo_request_id(response):
        if "request_id" in g:
            response.headers["X-Request-ID"] = g.request_id
        return response


def _current_actor() -> User | None:
    if not has_request_context():
        return None
    try:
        return get_current_user()
    except RuntimeError:  # no JWT verified for this request (public route)
        return None


def audit(
    action: str,
    resource_type: str | None = None,
    resource_id: int | None = None,
    patient_id: int | None = None,
    details: dict[str, Any] | None = None,
    *,
    outcome: AuditOutcome = AuditOutcome.SUCCESS,
    actor: User | None = None,
) -> AuditLog:
    """Add an audit entry to the current session. The caller's commit persists it."""
    actor = actor or _current_actor()
    entry = AuditLog(
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        outcome=outcome,
        details=details or {},
        actor_id=actor.id if actor else None,
        actor_role=actor.role.value if actor else None,
    )
    if has_request_context():
        entry.request_id = g.get("request_id")
        entry.ip_address = request.remote_addr
        entry.user_agent = (request.user_agent.string or "")[:512] or None
    db.session.add(entry)
    return entry


def record_and_commit(*args, **kwargs) -> AuditLog:
    """Write an entry that must persist even though the request will fail."""
    db.session.rollback()  # never commit half-done work along with it
    entry = audit(*args, **kwargs)
    db.session.commit()
    return entry
