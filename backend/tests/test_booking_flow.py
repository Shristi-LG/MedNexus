"""End-to-end v1 flow on the new stack: availability -> slots -> booking -> record -> history."""

import csv
import io
from datetime import UTC, datetime, timedelta

from app.models import Role
from tests.factories import auth, make_user


def _tomorrow() -> str:
    return (datetime.now(UTC) + timedelta(days=1)).date().isoformat()


def _publish_morning(client, doctor):
    res = client.post(
        "/api/doctor/availability",
        json={"slots": [{"date": _tomorrow(), "morning": True, "evening": False}]},
        headers=auth(doctor),
    )
    assert res.status_code == 200, res.json


def test_full_visit_flow(client):
    doctor = make_user(Role.DOCTOR)
    patient = make_user(Role.PATIENT)
    _publish_morning(client, doctor)

    slots = client.get(f"/api/doctors/{doctor.id}/availability", headers=auth(patient)).json
    assert [s["time"] for s in slots] == [f"{_tomorrow()}T{h:02d}:00:00Z" for h in (8, 9, 10, 11)]

    booked = client.post(
        "/api/appointments",
        json={"doctor_id": doctor.id, "datetime": slots[0]["time"]},
        headers=auth(patient),
    )
    assert booked.status_code == 201
    appt_id = booked.json["appointment"]["id"]
    assert booked.json["appointment"]["status"] == "booked"

    slots_after = client.get(f"/api/doctors/{doctor.id}/availability", headers=auth(patient)).json
    assert slots[0] not in slots_after

    again = client.post(
        "/api/appointments",
        json={"doctor_id": doctor.id, "datetime": slots[0]["time"]},
        headers=auth(make_user(Role.PATIENT)),
    )
    assert again.status_code == 409
    assert again.json["error"]["code"] == "slot_taken"

    record = client.put(
        f"/api/appointments/{appt_id}/history",
        json={"diagnosis": '=HYPERLINK("x")', "treatment_notes": "rest", "medicines": ["A"]},
        headers=auth(doctor),
    )
    assert record.status_code == 200
    assert (
        client.put(f"/api/appointments/{appt_id}/complete", headers=auth(doctor)).status_code == 200
    )
    second = client.put(f"/api/appointments/{appt_id}/complete", headers=auth(doctor))
    assert second.status_code == 409

    history = client.get(f"/api/patients/{patient.id}/history", headers=auth(patient)).json
    assert [h["id"] for h in history] == [appt_id]

    export = client.get(f"/api/patients/{patient.id}/export-history", headers=auth(doctor))
    assert export.status_code == 200
    rows = list(csv.reader(io.StringIO(export.get_data(as_text=True))))
    diagnosis = rows[1][rows[0].index("Diagnosis")]
    assert diagnosis.startswith("'=")  # formula neutralised


def test_offset_datetimes_are_converted_to_utc(client):
    doctor = make_user(Role.DOCTOR)
    patient = make_user(Role.PATIENT)
    _publish_morning(client, doctor)
    # 13:30 in IST is 08:00 UTC.
    res = client.post(
        "/api/appointments",
        json={"doctor_id": doctor.id, "datetime": f"{_tomorrow()}T13:30:00+05:30"},
        headers=auth(patient),
    )
    assert res.status_code == 201
    assert res.json["appointment"]["datetime"] == f"{_tomorrow()}T08:00:00Z"


def test_patient_cannot_read_another_patients_history(client):
    me, other = make_user(Role.PATIENT), make_user(Role.PATIENT)
    res = client.get(f"/api/patients/{other.id}/history", headers=auth(me))
    assert res.status_code == 403


def test_doctor_cannot_remove_session_with_bookings(client):
    doctor = make_user(Role.DOCTOR)
    patient = make_user(Role.PATIENT)
    _publish_morning(client, doctor)
    client.post(
        "/api/appointments",
        json={"doctor_id": doctor.id, "datetime": f"{_tomorrow()}T09:00:00Z"},
        headers=auth(patient),
    )
    res = client.post(
        "/api/doctor/availability",
        json={"slots": [{"date": _tomorrow(), "morning": False, "evening": True}]},
        headers=auth(doctor),
    )
    assert res.status_code == 400
    assert res.json["error"]["code"] == "session_has_bookings"
