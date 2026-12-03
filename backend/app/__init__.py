"""MedNexus API: application factory."""

from flask import Flask

from app import extensions
from app.config import get_config
from app.errors import register_error_handlers
from app.extensions import cors, db, jwt, limiter, migrate, redis_store


def create_app(config_name: str | None = None) -> Flask:
    config = get_config(config_name)
    config.validate()

    app = Flask(__name__)
    app.config.from_object(config)

    db.init_app(app)
    migrate.init_app(app, db, compare_type=True, render_as_batch=False)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        expose_headers=["X-Request-ID"],
    )
    redis_store.init_app(app)
    limiter.init_app(app)
    # (Not imported by name: importing the app.api package would shadow it here.)
    extensions.api.init_app(app)

    from app import (
        models,  # noqa: F401  (register models with SQLAlchemy and Alembic)
        security,  # noqa: F401  (JWT user loader)
    )
    from app.api import register_blueprints
    from app.audit import init_request_context

    init_request_context(app)
    register_blueprints(app)
    register_error_handlers(app)
    _register_cli(app)

    return app


def _register_cli(app: Flask) -> None:
    import click

    @app.cli.command("seed")
    @click.option("--demo", is_flag=True, help="Also create demo doctor and patient accounts.")
    def seed_command(demo: bool) -> None:
        """Create departments and the first admin (safe to re-run)."""
        from scripts.seed import seed

        for line in seed(demo=demo):
            click.echo(line)
