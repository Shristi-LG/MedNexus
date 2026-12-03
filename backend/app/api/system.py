import logging

from flask import Blueprint, jsonify
from sqlalchemy import text

from app.extensions import db, redis_store

log = logging.getLogger(__name__)
bp = Blueprint("system", __name__)


@bp.get("/")
def index():
    return jsonify({"status": "ok", "message": "MedNexus API running"})


@bp.get("/api/health")
@bp.get("/api/v1/health")
def health():
    """Public liveness/readiness check for Docker and Cloud Run."""
    checks = {}
    try:
        db.session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        log.exception("Health check: database unavailable")
        db.session.rollback()
        checks["database"] = "unavailable"
    try:
        redis_store.client.ping()
        checks["redis"] = "ok"
    except Exception:
        log.exception("Health check: redis unavailable")
        checks["redis"] = "unavailable"

    healthy = all(v == "ok" for v in checks.values())
    return jsonify({"status": "ok" if healthy else "degraded", "checks": checks}), (
        200 if healthy else 503
    )
