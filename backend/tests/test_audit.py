import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.extensions import db
from app.models import AuditOutcome, Role
from tests.factories import PASSWORD, auth, make_appointment, make_record, make_user
from tests.helpers import audit_entries


@pytest.fixture
def visit():
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    return doctor, patient, make_appointment(patient, doctor)


def test_viewing_history_writes_one_entry_with_request_context(client, visit):
    doctor, patient, _ = visit
    res = client.get(
        f"/api/v1/patients/{patient.id}/history",
        headers={**auth(doctor), "X-Request-ID": "req-123", "User-Agent": "pytest-agent"},
    )
    assert res.status_code == 200
    assert res.headers["X-Request-ID"] == "req-123"

    [entry] = audit_entries(action="history.view")
    assert entry.outcome == AuditOutcome.SUCCESS
    assert (entry.actor_id, entry.actor_role, entry.patient_id) == (doctor.id, "doctor", patient.id)
    assert (entry.request_id, entry.user_agent) == ("req-123", "pytest-agent")
    assert entry.ip_address


def test_request_id_is_generated_when_missing_or_malformed(client):
    res = client.get("/api/v1/health", headers={"X-Request-ID": "bad id with spaces"})
    assert len(res.headers["X-Request-ID"]) == 32


def test_saving_a_record_logs_field_names_not_values(client, visit):
    doctor, patient, appt = visit
    body = {
        "diagnosis": "Migraine",
        "treatment_notes": "Rest in a dark room",
        "prescription_items": [{"medicine": "Paracetamol", "dosage": "500 mg"}],
    }
    url = f"/api/v1/appointments/{appt.id}/record"
    assert client.put(url, json=body, headers=auth(doctor)).status_code == 201

    [created] = audit_entries(action="record.create")
    assert created.patient_id == patient.id
    assert sorted(created.details["fields"]) == [
        "diagnosis",
        "prescription_items",
        "treatment_notes",
    ]
    assert "Migraine" not in str(created.details)

    body["diagnosis"] = "Tension headache"
    assert client.put(url, json=body, headers=auth(doctor)).status_code == 200
    [updated] = audit_entries(action="record.update")
    assert updated.details == {"fields": ["diagnosis"]}


def test_reading_a_record_is_audited(client, visit):
    _, patient, appt = visit
    make_record(appt)
    res = client.get(f"/api/v1/appointments/{appt.id}/record", headers=auth(patient))
    assert res.status_code == 200
    [entry] = audit_entries(action="record.view")
    assert (entry.actor_id, entry.patient_id) == (patient.id, patient.id)


def test_exporting_writes_one_entry(client, visit):
    doctor, patient, _ = visit
    client.post(f"/api/v1/patients/{patient.id}/history/export", json={}, headers=auth(doctor))
    [entry] = audit_entries(action="history.export")
    assert entry.outcome == AuditOutcome.SUCCESS
    assert (entry.actor_id, entry.patient_id) == (doctor.id, patient.id)


def test_a_rejected_request_writes_no_entry(client, visit):
    doctor, _, appt = visit
    res = client.put(
        f"/api/v1/appointments/{appt.id}/record",
        json={"diagnosis": "x", "prescription_items": "not-a-list"},
        headers=auth(doctor),
    )
    assert res.status_code == 422
    assert audit_entries() == []


def test_entry_rolls_back_with_its_action(client, visit, monkeypatch):
    doctor, _, appt = visit
    make_record(appt)

    def broken_commit():
        raise RuntimeError("database went away")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    res = client.post(f"/api/v1/appointments/{appt.id}/complete", headers=auth(doctor))
    monkeypatch.undo()
    assert res.status_code == 500
    assert audit_entries(action="appointment.complete") == []


def test_failed_login_is_audited_without_actor(client):
    user = make_user(Role.PATIENT)
    client.post("/api/v1/auth/login", json={"email": user.email, "password": "wrong"})
    [entry] = audit_entries(action="auth.login_failed")
    assert entry.actor_id is None
    assert entry.resource_id == user.id
    assert entry.details == {"reason": "bad_password"}


@pytest.mark.parametrize(
    "statement",
    ["UPDATE audit_logs SET action = 'tampered'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"],
)
def test_audit_log_is_append_only_in_the_database(client, statement):
    client.post("/api/v1/auth/login", json={"email": "x@example.test", "password": PASSWORD})
    assert audit_entries()

    savepoint = db.session.begin_nested()
    with pytest.raises(DBAPIError, match="permission denied|append-only"):
        db.session.execute(text(statement))
    savepoint.rollback()
    assert audit_entries()


def test_admin_can_search_the_audit_log(client, visit):
    doctor, patient, appt = visit
    client.get(f"/api/v1/patients/{patient.id}/history", headers=auth(doctor))
    client.put(
        f"/api/v1/appointments/{appt.id}/record", json={"diagnosis": "x"}, headers=auth(doctor)
    )
    client.get(f"/api/v1/patients/{patient.id}/history", headers=auth(make_user(Role.DOCTOR)))

    admin = make_user(Role.ADMIN)

    def search(**params):
        res = client.get("/api/v1/admin/audit-logs", query_string=params, headers=auth(admin))
        assert res.status_code == 200, res.json
        return res.json

    everything = search(patient_id=patient.id)
    assert everything["total"] == 3
    assert everything["items"][0]["patient_name"] == patient.full_name

    assert search(patient_id=patient.id, outcome="denied")["total"] == 1
    assert search(actor_id=doctor.id, action="record.*")["total"] == 1
    assert search(patient_id=patient.id, action="history.view")["total"] == 2

    page = search(patient_id=patient.id, per_page=2, page=2)
    assert (page["page"], len(page["items"]), page["total"]) == (2, 1, 3)
    assert search(patient_id=patient.id, **{"from": "2100-01-01T00:00:00Z"})["total"] == 0


def test_audit_search_rejects_bad_filters(client):
    res = client.get("/api/v1/admin/audit-logs?outcome=maybe", headers=auth(make_user(Role.ADMIN)))
    assert res.status_code == 422
    assert "outcome" in res.json["error"]["details"]
