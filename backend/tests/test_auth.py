import pytest

from app.extensions import db
from app.models import Role, User
from tests.factories import PASSWORD, auth, make_user


def signup(client, **overrides):
    body = {"firstName": "Asha", "email": "asha@example.test", "password": "long-enough-1"}
    body.update(overrides)
    return client.post("/api/signup", json=body)


def test_signup_creates_patient_with_profile(client):
    res = signup(client)
    assert res.status_code == 201
    assert res.json["token"]
    assert res.json["user"]["role"] == "patient"
    user = db.session.get(User, res.json["user"]["id"])
    assert user.patient_profile is not None
    assert user.password_hash.startswith("$2b$")  # bcrypt


def test_signup_email_is_case_insensitive_unique(client):
    assert signup(client).status_code == 201
    res = signup(client, email="ASHA@Example.TEST")
    assert res.status_code == 409
    assert res.json["error"]["code"] == "email_taken"


def test_signup_rejects_short_password(client):
    res = signup(client, password="short")
    assert res.status_code == 400
    assert "8 characters" in res.json["error"]["message"]


def test_login_returns_token(client):
    user = make_user(Role.DOCTOR)
    res = client.post(
        "/api/login", json={"email": user.email, "password": PASSWORD, "role": "doctor"}
    )
    assert res.status_code == 200
    assert res.json["user"]["id"] == user.id


@pytest.mark.parametrize("case", ["wrong_password", "unknown_email", "wrong_role"])
def test_login_failures_do_not_reveal_which_part_was_wrong(client, case):
    user = make_user(Role.PATIENT)
    body = {"email": user.email, "password": PASSWORD, "role": "patient"}
    if case == "wrong_password":
        body["password"] = "not-the-password"
    elif case == "unknown_email":
        body["email"] = "nobody@example.test"
    else:
        body["role"] = "doctor"
    res = client.post("/api/login", json=body)
    assert res.status_code == 401
    assert res.json["error"] == {
        "code": "invalid_credentials",
        "message": "Invalid credentials.",
        "details": {},
    }


def test_blacklisted_user_cannot_log_in(client):
    user = make_user(Role.PATIENT, is_blacklisted=True)
    res = client.post(
        "/api/login", json={"email": user.email, "password": PASSWORD, "role": "patient"}
    )
    assert res.status_code == 403


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/admin/dashboard"),
        ("get", "/api/doctor/dashboard"),
        ("get", "/api/patient/dashboard"),
        ("post", "/api/appointments"),
        ("get", "/api/patients/1/history"),
    ],
)
def test_protected_endpoints_require_a_token(client, method, path):
    res = getattr(client, method)(path)
    assert res.status_code == 401
    assert res.json["error"]["code"] == "unauthorized"


def test_wrong_role_is_forbidden(client):
    patient = make_user(Role.PATIENT)
    res = client.get("/api/admin/dashboard", headers=auth(patient))
    assert res.status_code == 403
    assert res.json["error"]["code"] == "forbidden"


def test_garbage_token_rejected(client):
    res = client.get("/api/patient/dashboard", headers={"Authorization": "Bearer nope"})
    assert res.status_code == 401
    assert res.json["error"]["code"] == "invalid_token"
