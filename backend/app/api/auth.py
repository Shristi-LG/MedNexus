from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import current_user, get_jwt, jwt_required

from app.api import json_body
from app.extensions import limiter
from app.schemas import v1
from app.services import auth as auth_service
from app.services import tokens

bp = Blueprint("auth", __name__)


def _ip_and_email() -> str:
    data = request.get_json(silent=True)
    email = data.get("email") if isinstance(data, dict) else None
    email = email.strip().lower() if isinstance(email, str) else ""
    return f"{request.remote_addr}|{email}"


def _login_limit() -> str:
    return current_app.config["LOGIN_RATE_LIMIT"]


def _token_body(message: str, user, pair: dict) -> dict:
    return {
        "message": message,
        "token": pair["access_token"],  # v1 name, kept until the Vue client moves to v2
        **pair,
        "user": v1.user(user),
    }


@bp.post("/signup")
@bp.post("/auth/signup")
def signup():
    data = json_body()
    user, pair = auth_service.signup_patient(
        data.get("firstName") or data.get("name"), data.get("email"), data.get("password")
    )
    return jsonify(_token_body("User registered", user, pair)), 201


@bp.post("/login")
@bp.post("/auth/login")
@limiter.limit(_login_limit, key_func=_ip_and_email)
@limiter.limit(lambda: current_app.config["LOGIN_IP_RATE_LIMIT"])
def login():
    data = json_body()
    user, pair = auth_service.authenticate(
        data.get("email"), data.get("password"), data.get("role")
    )
    return jsonify(_token_body("Logged in", user, pair))


@bp.post("/auth/refresh")
@jwt_required(refresh=True)
def refresh():
    pair = tokens.rotate(current_user, get_jwt())
    return jsonify({"token": pair["access_token"], **pair})


@bp.post("/auth/logout")
@jwt_required()
def logout():
    tokens.logout(current_user, json_body().get("refresh_token"))
    return jsonify({"message": "Logged out"})


@bp.get("/auth/me")
@jwt_required()
def me():
    body = v1.user(current_user)
    if current_user.doctor_profile is not None:
        body["doctor"] = v1.doctor(current_user.doctor_profile)
    return jsonify(body)
