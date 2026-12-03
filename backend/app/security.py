"""Authentication helpers: password hashing, current-user loading, role checks."""

from functools import wraps

from flask import current_app
from flask_jwt_extended import create_access_token, current_user, verify_jwt_in_request
from passlib.hash import bcrypt

from app.errors import Forbidden
from app.extensions import db, jwt
from app.models import Role, User


def hash_password(password: str) -> str:
    return bcrypt.using(rounds=current_app.config["BCRYPT_ROUNDS"]).hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.verify(password, password_hash)
    except ValueError:
        return False


def issue_access_token(user: User) -> str:
    return create_access_token(identity=str(user.id), additional_claims={"role": user.role.value})


@jwt.user_lookup_loader
def load_user(_header: dict, payload: dict) -> User | None:
    return db.session.get(User, int(payload["sub"]))


def roles_required(*roles: str | Role):
    """Require a valid access token whose user has one of the given roles."""
    allowed = {Role(r) for r in roles}

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            if current_user.role not in allowed:
                raise Forbidden()
            return fn(*args, **kwargs)

        return wrapper

    return decorator
