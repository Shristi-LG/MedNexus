from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app import create_app
from app.extensions import db


def test_health_ok(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json == {"status": "ok", "checks": {"database": "ok", "redis": "ok"}}
    assert client.get("/api/health").status_code == 200


def test_health_reports_redis_outage(app, client, monkeypatch):
    class DeadRedis:
        def ping(self):
            raise ConnectionError("down")

    monkeypatch.setitem(app.extensions, "redis", DeadRedis())
    res = client.get("/api/health")
    assert res.status_code == 503
    assert res.json["status"] == "degraded"
    assert res.json["checks"]["redis"] == "unavailable"


def test_unknown_route_uses_error_envelope(client):
    res = client.get("/api/nope")
    assert res.status_code == 404
    assert res.json["error"]["code"] == "not_found"
    assert set(res.json["error"]) == {"code", "message", "details"}


def test_wrong_method_uses_error_envelope(client):
    res = client.delete("/api/health")
    assert res.status_code == 405
    assert res.json["error"]["code"] == "method_not_allowed"


def test_unexpected_error_returns_500_without_details():
    app = create_app("testing")

    @app.get("/api/_boom")
    def boom():
        raise RuntimeError("secret internals")

    res = app.test_client().get("/api/_boom")
    assert res.status_code == 500
    assert res.json["error"]["code"] == "internal_error"
    assert "secret" not in res.get_data(as_text=True)


def test_models_match_migrations(app):
    """Fails if a model changed without a migration (same as `flask db check`)."""
    with app.app_context():
        ctx = MigrationContext.configure(db.session.connection(), opts={"compare_type": True})
        assert compare_metadata(ctx, db.metadata) == []
