"""Medical records, completion and history."""

import pytest

from app.models import AppointmentStatus, Role, VisitType
from tests.factories import auth, make_appointment, make_record, make_user, tomorrow_at

RECORD = {
    "diagnosis": "Acute bronchitis",
    "treatment_notes": "Steam inhalation",
    "prescription_items": [
        {
            "medicine": "Amoxicillin",
            "dosage": "500 mg",
            "frequency": "3x daily",
            "duration_days": 5,
        },
        {"medicine": "Cough syrup", "instructions": "At night"},
    ],
}


@pytest.fixture
def visit():
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    return doctor, patient, make_appointment(patient, doctor)


def test_record_round_trip(client, visit):
    doctor, patient, appt = visit
    url = f"/api/v1/appointments/{appt.id}/record"
    res = client.put(url, json=RECORD, headers=auth(doctor))
    assert res.status_code == 201, res.json
    assert [i["medicine"] for i in res.json["prescription_items"]] == ["Amoxicillin", "Cough syrup"]

    replaced = client.put(
        url,
        json={**RECORD, "prescription_items": RECORD["prescription_items"][:1]},
        headers=auth(doctor),
    )
    assert replaced.status_code == 200
    assert replaced.json["id"] == res.json["id"]
    assert len(replaced.json["prescription_items"]) == 1

    read = client.get(url, headers=auth(patient))
    assert read.status_code == 200
    assert read.json["diagnosis"] == "Acute bronchitis"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"diagnosis": "  "}, "diagnosis"),
        ({"treatment_notes": "no diagnosis"}, "diagnosis"),
        ({"diagnosis": "x", "prescription_items": [{"dosage": "1"}]}, "prescription_items"),
        (
            {"diagnosis": "x", "prescription_items": [{"medicine": "A", "duration_days": 0}]},
            "prescription_items",
        ),
        ({"diagnosis": "x", "prescription_items": [{"medicine": "A"}] * 31}, "prescription_items"),
    ],
)
def test_invalid_records_are_rejected(client, visit, body, field):
    doctor, _, appt = visit
    res = client.put(f"/api/v1/appointments/{appt.id}/record", json=body, headers=auth(doctor))
    assert res.status_code == 422
    assert field in res.json["error"]["details"]


def test_missing_record_is_404(client, visit):
    _, patient, appt = visit
    assert (
        client.get(f"/api/v1/appointments/{appt.id}/record", headers=auth(patient)).status_code
        == 404
    )


def test_completion_requires_a_record(client, visit):
    doctor, _, appt = visit
    url = f"/api/v1/appointments/{appt.id}/complete"
    res = client.post(url, headers=auth(doctor))
    assert res.status_code == 409
    assert res.json["error"]["code"] == "record_required"

    make_record(appt)
    done = client.post(url, headers=auth(doctor))
    assert done.status_code == 200
    assert done.json["status"] == "completed" and done.json["completed_at"]
    assert client.post(url, headers=auth(doctor)).json["error"]["code"] == "appointment_closed"


def test_history_lists_completed_visits_with_records(client, visit):
    doctor, patient, appt = visit
    make_record(appt, items=[{"medicine": "Cetirizine"}])
    appt.status = AppointmentStatus.COMPLETED
    make_appointment(patient, doctor, tomorrow_at(11))  # still booked: not history
    emergency = make_appointment(
        patient,
        doctor,
        tomorrow_at(12),
        status=AppointmentStatus.COMPLETED,
        visit_type=VisitType.EMERGENCY,
    )
    make_record(emergency, diagnosis="Sprain")

    res = client.get(f"/api/v1/patients/{patient.id}/history", headers=auth(patient))
    assert res.status_code == 200
    assert res.json["total"] == 2
    first = next(i for i in res.json["items"] if i["id"] == appt.id)
    assert first["record"]["prescription_items"][0]["medicine"] == "Cetirizine"

    only = client.get(
        f"/api/v1/patients/{patient.id}/history?visit_type=emergency", headers=auth(patient)
    ).json
    assert [i["id"] for i in only["items"]] == [emergency.id]


def test_patient_cannot_read_another_patients_history(client):
    me, other = make_user(Role.PATIENT), make_user(Role.PATIENT)
    res = client.get(f"/api/v1/patients/{other.id}/history", headers=auth(me))
    assert res.status_code == 403
