"""HTTP layer under /api/v1. Views validate input with Marshmallow schemas, call one
service function and serialise the result; they never query the database or decide
access themselves. Auth decorators sit above the schema decorators so a request without
a token gets 401 before its body is validated.
"""

from flask import Flask

from app.extensions import api

API_PREFIX = "/api/v1"
PUBLIC = [{}]  # OpenAPI: no auth needed


def register_blueprints(app: Flask) -> None:
    from app.api import admin, appointments, auth, directory, doctors, patients, system

    for module in (auth, directory, appointments, patients, doctors, admin):
        api.register_blueprint(module.bp)
    app.register_blueprint(system.bp)
