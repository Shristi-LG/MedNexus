import pytest

from app.extensions import db
from app.models import Role, User
from tests.factories import PASSWORD, auth, make_user


def signup(client, **overrides):
    body = {"full_name": "Asha Rao", "email": "asha@example.test", "password": "long-enough-1"}
    body.update(overrides)
    return client.post("/api/v1/auth/signup", json=body)


def test_signup_creates_patient_with_profile(client):
    res = signup(client)
    assert res.status_code == 201
    assert res.json["access_token"] and res.json["refresh_token"]
    assert res.json["user"]["role"] == "patient"
    user = db.session.get(User, res.json["user"]["id"])
    assert user.patient_profile is not None
    assert user.full_name == "Asha Rao"
    assert user.password_hash.startswith("$2b$")  # bcrypt


def test_signup_email_is_case_insensitive_unique(client):
    assert signup(client).status_code == 201
    res = signup(client, email="ASHA@Example.TEST")
    assert res.status_code == 409
    assert res.json["error"]["code"] == "email_taken"


def test_signup_validation_errors_are_listed_per_field(client):
    res = signup(client, password="short", email="not-an-email")
    assert res.status_code == 422
    error = res.json["error"]
    assert error["code"] == "validation_failed"
    assert set(error["details"]) == {"password", "email"}


def test_signup_cannot_choose_a_role(client):
    res = signup(client, role="admin")
    assert res.status_code == 422
    assert res.json["error"]["details"] == {"role": ["Unknown field."]}


def test_login_returns_tokens_and_user(client):
    user = make_user(Role.DOCTOR)
    res = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD, "role": "doctor"}
    )
    assert res.status_code == 200
    assert res.json["user"]["id"] == user.id
    assert "password" not in str(res.json["user"])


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
    res = client.post("/api/v1/auth/login", json=body)
    assert res.status_code == 401
    assert res.json == {
        "error": {
            "code": "invalid_credentials",
            "message": "Invalid email or password.",
            "details": {},
        }
    }


def test_blacklisted_user_cannot_log_in(client):
    user = make_user(Role.PATIENT, is_blacklisted=True)
    res = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert res.status_code == 403
    assert res.json["error"]["code"] == "account_suspended"


def test_wrong_role_is_forbidden(client):
    res = client.get("/api/v1/admin/stats", headers=auth(make_user(Role.PATIENT)))
    assert res.status_code == 403
    assert res.json["error"]["code"] == "forbidden"


def test_garbage_token_rejected(client):
    res = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer nope"})
    assert res.status_code == 401
    assert res.json["error"]["code"] == "invalid_token"


def test_me_includes_the_role_profile(client):
    doctor = make_user(Role.DOCTOR)
    res = client.get("/api/v1/auth/me", headers=auth(doctor))
    assert res.json["id"] == doctor.id
    assert res.json["doctor"]["department"]["id"] == doctor.doctor_profile.department_id
    assert res.json["patient"] is None
