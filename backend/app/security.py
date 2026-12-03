"""Authentication helpers: password hashing, current-user loading, role checks."""

from functools import wraps

from flask import current_app, request
from flask_jwt_extended import current_user, verify_jwt_in_request
from passlib.hash import bcrypt

from app.errors import Forbidden, error_response
from app.extensions import db, jwt
from app.models import AuditOutcome, Role, User


def hash_password(password: str) -> str:
    return bcrypt.using(rounds=current_app.config["BCRYPT_ROUNDS"]).hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.verify(password, password_hash)
    except ValueError:
        return False


@jwt.user_lookup_loader
def load_user(_header: dict, payload: dict) -> User | None:
    """Runs on every authenticated request, so a blacklisted or deactivated user's
    still-valid token stops working immediately."""
    user = db.session.get(User, int(payload["sub"]))
    if user is None or not user.can_sign_in:
        return None
    return user


@jwt.user_lookup_error_loader
def user_rejected(_header: dict, payload: dict):
    user = db.session.get(User, int(payload["sub"]))
    if user is not None and not user.can_sign_in:
        return error_response(401, "account_disabled", "This account has been disabled.")
    return error_response(401, "unauthorized", "Authentication is required.")


def roles_required(*roles: str | Role):
    """Require a valid access token whose user has one of the given roles.

    The allowed roles are exposed as `view.allowed_roles` so tests can check every route.
    """
    allowed = frozenset(Role(r) for r in roles)

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            if current_user.role not in allowed:
                from app.audit import record_and_commit

                record_and_commit(
                    "auth.role_denied",
                    "endpoint",
                    None,
                    details={"endpoint": request.endpoint, "method": request.method},
                    outcome=AuditOutcome.DENIED,
                )
                raise Forbidden()
            return fn(*args, **kwargs)

        wrapper.allowed_roles = allowed
        return wrapper

    return decorator
