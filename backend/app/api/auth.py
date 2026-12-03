from flask import Blueprint, jsonify

from app.api import json_body
from app.schemas import v1
from app.security import issue_access_token
from app.services import auth as auth_service

bp = Blueprint("auth", __name__)


@bp.post("/signup")
def signup():
    data = json_body()
    user = auth_service.signup_patient(
        data.get("firstName") or data.get("name"), data.get("email"), data.get("password")
    )
    return jsonify(
        {"message": "User registered", "token": issue_access_token(user), "user": v1.user(user)}
    ), 201


@bp.post("/login")
def login():
    data = json_body()
    user = auth_service.authenticate(data.get("email"), data.get("password"), data.get("role"))
    return jsonify(
        {"message": "Logged in", "token": issue_access_token(user), "user": v1.user(user)}
    )
