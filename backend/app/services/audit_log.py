"""Admin search over the audit log."""

from sqlalchemy import select

from app.extensions import db
from app.models import AuditLog, AuditOutcome, User
from app.services import paginate, to_utc


def search(filters: dict) -> dict:
    """Filter by actor_id, patient_id, action ('record.*' matches a prefix), outcome and a
    from/to date range; newest first, paginated."""
    query = select(AuditLog)
    if filters.get("actor_id") is not None:
        query = query.where(AuditLog.actor_id == filters["actor_id"])
    if filters.get("patient_id") is not None:
        query = query.where(AuditLog.patient_id == filters["patient_id"])
    if action := (filters.get("action") or "").strip():
        if action.endswith("*"):
            prefix = action[:-1].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            query = query.where(AuditLog.action.like(prefix + "%", escape="\\"))
        else:
            query = query.where(AuditLog.action == action)
    if filters.get("outcome"):
        query = query.where(AuditLog.outcome == AuditOutcome(filters["outcome"]))
    if filters.get("from_"):
        query = query.where(AuditLog.occurred_at >= to_utc(filters["from_"]))
    if filters.get("to"):
        query = query.where(AuditLog.occurred_at <= to_utc(filters["to"]))

    result = paginate(
        query.order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc()),
        filters.get("page", 1),
        filters.get("per_page", 20),
    )
    ids = {e.actor_id for e in result["items"]} | {e.patient_id for e in result["items"]}
    ids.discard(None)
    names = (
        dict(db.session.execute(select(User.id, User.full_name).where(User.id.in_(ids))).all())
        if ids
        else {}
    )
    result["items"] = [
        {
            **{
                c: getattr(e, c)
                for c in (
                    "id",
                    "occurred_at",
                    "actor_id",
                    "actor_role",
                    "action",
                    "resource_type",
                    "resource_id",
                    "patient_id",
                    "request_id",
                    "ip_address",
                    "user_agent",
                    "details",
                )
            },
            "outcome": e.outcome.value,
            "actor_name": names.get(e.actor_id),
            "patient_name": names.get(e.patient_id),
        }
        for e in result["items"]
    ]
    return result
