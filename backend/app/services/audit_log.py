"""Admin search over the audit log."""

from sqlalchemy import func, select

from app.errors import BadRequest
from app.extensions import db
from app.models import AuditLog, AuditOutcome, User
from app.utils import parse_iso_datetime

MAX_PER_PAGE = 100


def _int(value, name: str) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise BadRequest(f"{name} must be a whole number.") from None


def search(args) -> dict:
    """Filter by actor_id, patient_id, action ('record.*' matches a prefix), outcome and a
    from/to date range; newest first, paginated."""
    page = max(_int(args.get("page"), "page") or 1, 1)
    per_page = min(max(_int(args.get("per_page"), "per_page") or 20, 1), MAX_PER_PAGE)

    filters = []
    if (actor_id := _int(args.get("actor_id"), "actor_id")) is not None:
        filters.append(AuditLog.actor_id == actor_id)
    if (patient_id := _int(args.get("patient_id"), "patient_id")) is not None:
        filters.append(AuditLog.patient_id == patient_id)
    if action := (args.get("action") or "").strip():
        if action.endswith("*"):
            prefix = action[:-1].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            filters.append(AuditLog.action.like(prefix + "%", escape="\\"))
        else:
            filters.append(AuditLog.action == action)
    if outcome := (args.get("outcome") or "").strip():
        try:
            filters.append(AuditLog.outcome == AuditOutcome(outcome))
        except ValueError:
            raise BadRequest("outcome must be 'success' or 'denied'.") from None
    if args.get("from"):
        filters.append(AuditLog.occurred_at >= parse_iso_datetime(args["from"], "from"))
    if args.get("to"):
        filters.append(AuditLog.occurred_at <= parse_iso_datetime(args["to"], "to"))

    total = db.session.scalar(select(func.count()).select_from(AuditLog).where(*filters))
    items = list(
        db.session.scalars(
            select(AuditLog)
            .where(*filters)
            .order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc())
            .limit(per_page)
            .offset((page - 1) * per_page)
        )
    )
    ids = {i.actor_id for i in items} | {i.patient_id for i in items}
    ids.discard(None)
    names = (
        dict(db.session.execute(select(User.id, User.full_name).where(User.id.in_(ids))).all())
        if ids
        else {}
    )
    return {"items": items, "names": names, "page": page, "per_page": per_page, "total": total}
