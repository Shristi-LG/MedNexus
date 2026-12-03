from flask import current_app, request
from flask_jwt_extended import current_user, get_jwt, jwt_required
from flask_smorest import Blueprint

from app.api import API_PREFIX, PUBLIC
from app.extensions import limiter
from app.schemas import MessageSchema
from app.schemas.auth import (
    AuthResponseSchema,
    LoginSchema,
    LogoutSchema,
    SignupSchema,
    TokenPairSchema,
)
from app.schemas.users import MeSchema
from app.services import auth as auth_service
from app.services import tokens

bp = Blueprint("auth", __name__, url_prefix=f"{API_PREFIX}/auth", description="Sign-in and tokens")


def _ip_and_email() -> str:
    data = request.get_json(silent=True)
    email = data.get("email") if isinstance(data, dict) else None
    email = email.strip().lower() if isinstance(email, str) else ""
    return f"{request.remote_addr}|{email}"


@bp.post("/signup")
@bp.doc(security=PUBLIC)
@bp.arguments(SignupSchema)
@bp.response(201, AuthResponseSchema)
def signup(data):
    """Register a patient account and sign in."""
    user, pair = auth_service.signup_patient(data)
    return {**pair, "user": user}


@bp.post("/login")
@bp.doc(security=PUBLIC)
@limiter.limit(lambda: current_app.config["LOGIN_RATE_LIMIT"], key_func=_ip_and_email)
@limiter.limit(lambda: current_app.config["LOGIN_IP_RATE_LIMIT"])
@bp.arguments(LoginSchema)
@bp.response(200, AuthResponseSchema)
def login(data):
    """Sign in. Limited per IP and email, and per IP."""
    user, pair = auth_service.authenticate(data["email"], data["password"], data.get("role"))
    return {**pair, "user": user}


@bp.post("/refresh")
@bp.doc(description="Send the refresh token as the Bearer token. It is rotated on every use.")
@jwt_required(refresh=True)
@bp.response(200, TokenPairSchema)
def refresh():
    """Exchange a refresh token for a new token pair."""
    return tokens.rotate(current_user, get_jwt())


@bp.post("/logout")
@jwt_required()
@bp.arguments(LogoutSchema)
@bp.response(200, MessageSchema)
def logout(data):
    """Revoke the given refresh token, or every session if none is sent."""
    tokens.logout(current_user, data.get("refresh_token"))
    return {"message": "Logged out."}


@bp.get("/me")
@jwt_required()
@bp.response(200, MeSchema)
def me():
    """The signed-in user, with their patient or doctor profile."""
    return current_user
