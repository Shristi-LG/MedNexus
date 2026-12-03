"""Error classes and the JSON error handlers.

Every error response has the shape
    {"error": {"code": "slot_taken", "message": "...", "details": {}}}

Until the Vue client moves to the v2 endpoints (Milestone 3) the body also carries the
message at the top level, because the v1 pages read `data.message`.
"""

import logging

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from app.extensions import db, jwt

log = logging.getLogger(__name__)


class APIError(Exception):
    status_code = 400
    code = "bad_request"
    message = "The request could not be processed."

    def __init__(self, message: str | None = None, *, code: str | None = None, details=None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.code = code or self.code
        self.details = details or {}


class BadRequest(APIError):
    status_code = 400
    code = "bad_request"
    message = "The request is invalid."


class Unauthorized(APIError):
    status_code = 401
    code = "unauthorized"
    message = "Authentication is required."


class Forbidden(APIError):
    status_code = 403
    code = "forbidden"
    message = "You are not allowed to do this."


class NotFound(APIError):
    status_code = 404
    code = "not_found"
    message = "The resource was not found."


class Conflict(APIError):
    status_code = 409
    code = "conflict"
    message = "The request conflicts with the current state."


class ValidationFailed(APIError):
    status_code = 422
    code = "validation_failed"
    message = "The request failed validation."


def error_response(status: int, code: str, message: str, details=None):
    body = {
        "error": {"code": code, "message": message, "details": details or {}},
        "message": message,  # v1 compatibility, removed in Milestone 3
    }
    return jsonify(body), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(APIError)
    def handle_api_error(err: APIError):
        return error_response(err.status_code, err.code, err.message, err.details)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code = (err.name or "error").lower().replace(" ", "_").replace("'", "")
        return error_response(err.code or 500, code, err.description or err.name)

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        log.exception("Unhandled error")
        db.session.rollback()
        return error_response(500, "internal_error", "An unexpected error occurred.")

    _register_jwt_handlers()


def _register_jwt_handlers() -> None:
    @jwt.unauthorized_loader
    def missing_token(reason: str):
        return error_response(401, "unauthorized", "Authentication is required.")

    @jwt.invalid_token_loader
    def invalid_token(reason: str):
        return error_response(401, "invalid_token", "The access token is invalid.")

    @jwt.expired_token_loader
    def expired_token(header, payload):
        return error_response(401, "token_expired", "The access token has expired.")

    @jwt.revoked_token_loader
    def revoked_token(header, payload):
        return error_response(401, "token_revoked", "The access token has been revoked.")

    @jwt.user_lookup_error_loader
    def unknown_user(header, payload):
        return error_response(401, "unauthorized", "Authentication is required.")
