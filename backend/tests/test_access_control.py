"""Record-level access rules and the 401/403 contract for every protected route."""

import re
from datetime import timedelta

import pytest

from app.models import AppointmentStatus, AuditOutcome, Role, utcnow
from tests.factories import auth, make_appointment, make_record, make_user
from tests.helpers import audit_entries

PUBLIC_ENDPOINTS = {"static", "system.index", "system.health", "auth.signup", "auth.login"}
SAMPLE_UUID = "00000000-0000-4000-8000-000000000000"


def _protected_routes(app):
    for rule in app.url_map.iter_rules():
        if rule.endpoint in PUBLIC_ENDPOINTS or rule.endpoint.startswith("api-docs."):
            continue
        path = re.sub(r"<uuid:\w+>", SAMPLE_UUID, rule.rule)
        path = re.sub(r"<(?:\w+:)?\w+>", "1", path)
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            yield rule.endpoint, method, path


def test_every_protected_route_requires_a_token(app, client):
    routes = list(_protected_routes(app))
    assert len(routes) > 30
    for endpoint, method, path in routes:
        res = client.open(path, method=method)
        assert res.status_code == 401, (endpoint, method, path, res.status_code)
        assert res.json["error"]["code"] == "unauthorized"


def test_every_role_restricted_route_refuses_other_roles(app, client):
    users = {role: make_user(role) for role in Role}
    checked = 0
    for endpoint, method, path in _protected_routes(app):
        allowed = getattr(app.view_functions[endpoint], "allowed_roles", None)
        if not allowed:
            continue
        for role in set(Role) - allowed:
            res = client.open(path, method=method, headers=auth(users[role]))
            assert res.status_code == 403, (endpoint, method, role, res.status_code)
            checked += 1
    assert checked > 30
    assert audit_entries(action="auth.role_denied", outcome=AuditOutcome.DENIED)


def test_doctor_cannot_read_history_of_a_patient_they_never_saw(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    res = client.get(f"/api/v1/patients/{patient.id}/history", headers=auth(doctor))
    assert res.status_code == 403

    [entry] = audit_entries(action="history.view")
    assert entry.outcome == AuditOutcome.DENIED
    assert (entry.actor_id, entry.patient_id) == (doctor.id, patient.id)


def test_doctor_with_only_cancelled_appointments_is_refused(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    make_appointment(patient, doctor, status=AppointmentStatus.CANCELLED)
    res = client.get(f"/api/v1/patients/{patient.id}/history", headers=auth(doctor))
    assert res.status_code == 403


def test_treating_doctor_can_read_and_export_history(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    make_appointment(patient, doctor)
    headers = auth(doctor)
    assert client.get(f"/api/v1/patients/{patient.id}/history", headers=headers).status_code == 200
    export = client.post(f"/api/v1/patients/{patient.id}/history/export", json={}, headers=headers)
    assert export.status_code == 202


def test_admin_cannot_read_clinical_history(client):
    admin, patient = make_user(Role.ADMIN), make_user(Role.PATIENT)
    res = client.get(f"/api/v1/patients/{patient.id}/history", headers=auth(admin))
    assert res.status_code == 403


def test_admin_appointment_list_has_no_clinical_fields(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    make_record(make_appointment(patient, doctor), diagnosis="private diagnosis")
    body = client.get("/api/v1/appointments", headers=auth(make_user(Role.ADMIN))).json
    assert body["total"] >= 1
    assert body["items"][0]["has_record"] is True
    assert "private" not in str(body)


def test_doctor_cannot_touch_another_doctors_appointment(client):
    mine, other = make_user(Role.DOCTOR), make_user(Role.DOCTOR)
    appt = make_appointment(make_user(Role.PATIENT), other)
    calls = [
        ("record.update", "put", "record", {"diagnosis": "x"}),
        ("appointment.complete", "post", "complete", None),
    ]
    for action, method, path, body in calls:
        res = client.open(
            f"/api/v1/appointments/{appt.id}/{path}", method=method, json=body, headers=auth(mine)
        )
        assert res.status_code == 404  # existence is not revealed
        [entry] = audit_entries(action=action)
        assert entry.outcome == AuditOutcome.DENIED


def test_other_doctor_cannot_read_a_record(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    appt = make_appointment(patient, doctor)
    make_record(appt)
    res = client.get(f"/api/v1/appointments/{appt.id}/record", headers=auth(make_user("doctor")))
    assert res.status_code == 403
    assert audit_entries(action="record.view", outcome=AuditOutcome.DENIED)


def test_doctor_cannot_edit_a_completed_appointment(client):
    doctor = make_user(Role.DOCTOR)
    appt = make_appointment(make_user(Role.PATIENT), doctor, status=AppointmentStatus.COMPLETED)
    res = client.put(
        f"/api/v1/appointments/{appt.id}/record", json={"diagnosis": "x"}, headers=auth(doctor)
    )
    assert res.status_code == 409
    assert res.json["error"]["code"] == "appointment_closed"


def test_patient_cannot_cancel_someone_elses_appointment(client):
    appt = make_appointment(make_user(Role.PATIENT), make_user(Role.DOCTOR))
    res = client.post(
        f"/api/v1/appointments/{appt.id}/cancel", headers=auth(make_user(Role.PATIENT))
    )
    assert res.status_code == 404
    assert audit_entries(action="appointment.cancel", outcome=AuditOutcome.DENIED)


def test_cancellation_before_cutoff_succeeds(client):
    patient = make_user(Role.PATIENT)
    appt = make_appointment(
        patient, make_user(Role.DOCTOR), starts_at=utcnow() + timedelta(hours=3)
    )
    res = client.post(f"/api/v1/appointments/{appt.id}/cancel", headers=auth(patient))
    assert res.status_code == 200
    assert res.json["status"] == "cancelled"
    [entry] = audit_entries(action="appointment.cancel")
    assert entry.outcome == AuditOutcome.SUCCESS


@pytest.mark.parametrize("status", [AppointmentStatus.CANCELLED, AppointmentStatus.COMPLETED])
def test_only_booked_appointments_can_be_cancelled(client, status):
    patient = make_user(Role.PATIENT)
    appt = make_appointment(patient, make_user(Role.DOCTOR), status=status)
    res = client.post(f"/api/v1/appointments/{appt.id}/cancel", headers=auth(patient))
    assert res.status_code == 409


def test_cancellation_after_cutoff_is_refused(client):
    patient = make_user(Role.PATIENT)
    appt = make_appointment(
        patient, make_user(Role.DOCTOR), starts_at=utcnow() + timedelta(hours=1)
    )
    res = client.post(f"/api/v1/appointments/{appt.id}/cancel", headers=auth(patient))
    assert res.status_code == 409
    assert res.json["error"]["code"] == "cancellation_window_closed"
    assert audit_entries(action="appointment.cancel") == []  # a rule, not an access denial
