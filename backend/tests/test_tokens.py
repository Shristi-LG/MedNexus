import pytest

from app.models import Role
from tests.factories import PASSWORD, auth, make_user


def login(client, user, password=PASSWORD):
    return client.post(
        "/api/login", json={"email": user.email, "password": password, "role": user.role.value}
    )


def refresh(client, refresh_token):
    return client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {refresh_token}"})


def test_login_returns_access_and_refresh_tokens(client):
    body = login(client, make_user(Role.PATIENT)).json
    assert body["access_token"] and body["refresh_token"]
    assert body["token"] == body["access_token"]  # v1 field kept for the Vue app


def test_refresh_rotates_the_token(client):
    first = login(client, make_user(Role.PATIENT)).json["refresh_token"]
    res = refresh(client, first)
    assert res.status_code == 200
    second = res.json["refresh_token"]
    assert second != first
    assert refresh(client, second).status_code == 200


def test_reusing_a_rotated_token_revokes_the_whole_family(client):
    first = login(client, make_user(Role.PATIENT)).json["refresh_token"]
    second = refresh(client, first).json["refresh_token"]

    reuse = refresh(client, first)
    assert reuse.status_code == 401
    assert reuse.json["error"]["code"] == "token_revoked"
    # The legitimate-looking newer token is revoked too.
    assert refresh(client, second).status_code == 401


def test_access_token_cannot_be_used_to_refresh(client):
    access = login(client, make_user(Role.PATIENT)).json["access_token"]
    assert refresh(client, access).status_code == 401


def test_logout_revokes_the_refresh_token(client):
    body = login(client, make_user(Role.PATIENT)).json
    res = client.post(
        "/api/auth/logout",
        json={"refresh_token": body["refresh_token"]},
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert res.status_code == 200
    assert refresh(client, body["refresh_token"]).status_code == 401


def test_logout_without_token_revokes_every_session(client):
    user = make_user(Role.PATIENT)
    a = login(client, user).json
    b = login(client, user).json
    client.post("/api/auth/logout", headers={"Authorization": f"Bearer {a['access_token']}"})
    assert refresh(client, a["refresh_token"]).status_code == 401
    assert refresh(client, b["refresh_token"]).status_code == 401


@pytest.mark.parametrize("flag", ["is_blacklisted", "is_active"])
def test_disabled_users_still_valid_token_is_rejected(client, flag):
    user = make_user(Role.PATIENT)
    headers = auth(user)
    assert client.get("/api/patient/dashboard", headers=headers).status_code == 200

    # Blacklisted or deactivated by an admin while the token is still valid.
    admin = make_user(Role.ADMIN)
    path = "blacklist" if flag == "is_blacklisted" else "deactivate"
    assert client.post(f"/api/admin/users/{user.id}/{path}", headers=auth(admin)).status_code == 200

    res = client.get("/api/patient/dashboard", headers=headers)
    assert res.status_code == 401
    assert res.json["error"]["code"] == "account_disabled"


def test_disabled_user_cannot_refresh(client):
    user = make_user(Role.PATIENT)
    body = login(client, user).json
    client.post(f"/api/admin/users/{user.id}/blacklist", headers=auth(make_user(Role.ADMIN)))
    assert refresh(client, body["refresh_token"]).status_code == 401


def test_me_returns_current_user(client):
    doctor = make_user(Role.DOCTOR)
    res = client.get("/api/auth/me", headers=auth(doctor))
    assert res.json["id"] == doctor.id
    assert res.json["doctor"]["department"]


def test_login_is_rate_limited_per_ip_and_email(client):
    user = make_user(Role.PATIENT)
    for _ in range(5):
        assert login(client, user, password="wrong-password").status_code == 401
    res = login(client, user, password="wrong-password")
    assert res.status_code == 429
    assert res.json["error"]["code"] == "too_many_requests"
    # A different email from the same IP is not blocked by that limit.
    assert login(client, make_user(Role.PATIENT)).status_code == 200
