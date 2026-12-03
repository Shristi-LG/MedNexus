"""HTTP layer. Views validate input, call one service function and serialise the result;
they never query the database or decide access themselves.

Paths keep their v1 form under /api until Milestone 3 moves them to /api/v1.
"""

from flask import Flask, request

from app.errors import BadRequest


def json_body() -> dict:
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise BadRequest("Request body must be a JSON object.")
    return data


def register_blueprints(app: Flask) -> None:
    from app.api import admin, appointments, auth, directory, doctors, patients, system

    for module in (auth, directory, appointments, patients, doctors, admin):
        app.register_blueprint(module.bp, url_prefix="/api")
    app.register_blueprint(system.bp)
