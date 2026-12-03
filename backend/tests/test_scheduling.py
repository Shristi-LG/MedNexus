"""Availability blocks, slot generation and booking rules."""

from datetime import timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Appointment, AppointmentStatus, AvailabilityBlock, Role, utcnow
from tests.factories import auth, make_appointment, make_block, make_user, tomorrow_at
from tests.helpers import audit_entries


def iso(dt) -> str:
    return dt.isoformat()


def book(client, patient, doctor, starts_at, **extra):
    return client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor.id, "starts_at": iso(starts_at), **extra},
        headers=auth(patient),
    )


def slots(client, doctor, user):
    res = client.get(f"/api/v1/doctors/{doctor.id}/slots", headers=auth(user))
    assert res.status_code == 200, res.json
    return [s["starts_at"] for s in res.json]


@pytest.fixture
def doctor():
    return make_user(Role.DOCTOR)


@pytest.fixture
def patient():
    return make_user(Role.PATIENT)


# --- availability blocks ---


def test_doctor_adds_lists_and_removes_a_block(client, doctor):
    headers = auth(doctor)
    body = {"starts_at": iso(tomorrow_at(9)), "ends_at": iso(tomorrow_at(12))}
    res = client.post("/api/v1/doctors/me/availability", json=body, headers=headers)
    assert res.status_code == 201, res.json
    block_id = res.json["id"]

    listed = client.get("/api/v1/doctors/me/availability", headers=headers).json
    assert [(b["id"], b["booked"]) for b in listed] == [(block_id, 0)]

    assert (
        client.delete(f"/api/v1/doctors/me/availability/{block_id}", headers=headers).status_code
        == 204
    )
    assert client.get("/api/v1/doctors/me/availability", headers=headers).json == []


def test_overlapping_blocks_are_refused(client, doctor):
    make_block(doctor, tomorrow_at(9), hours=3)
    body = {"starts_at": iso(tomorrow_at(11)), "ends_at": iso(tomorrow_at(13))}
    res = client.post("/api/v1/doctors/me/availability", json=body, headers=auth(doctor))
    assert res.status_code == 409
    assert res.json["error"]["code"] == "block_overlap"


def test_adjacent_blocks_are_allowed(client, doctor):
    make_block(doctor, tomorrow_at(9), hours=3)
    body = {"starts_at": iso(tomorrow_at(12)), "ends_at": iso(tomorrow_at(13))}
    res = client.post("/api/v1/doctors/me/availability", json=body, headers=auth(doctor))
    assert res.status_code == 201


@pytest.mark.parametrize(
    ("start", "end", "field"),
    [
        (lambda: utcnow() - timedelta(hours=2), lambda: utcnow() + timedelta(hours=2), "starts_at"),
        (lambda: tomorrow_at(9), lambda: tomorrow_at(9, 10), "ends_at"),  # shorter than a slot
        (lambda: tomorrow_at(0), lambda: tomorrow_at(0) + timedelta(hours=17), "ends_at"),
    ],
)
def test_invalid_blocks_are_rejected(client, doctor, start, end, field):
    body = {"starts_at": iso(start()), "ends_at": iso(end())}
    res = client.post("/api/v1/doctors/me/availability", json=body, headers=auth(doctor))
    assert res.status_code == 422
    assert field in res.json["error"]["details"]


def test_naive_datetimes_are_rejected(client, doctor):
    body = {"starts_at": "2030-01-01T09:00:00", "ends_at": "2030-01-01T12:00:00"}
    res = client.post("/api/v1/doctors/me/availability", json=body, headers=auth(doctor))
    assert res.status_code == 422


def test_block_with_bookings_cannot_be_removed(client, doctor, patient):
    block = make_block(doctor)
    assert book(client, patient, doctor, tomorrow_at(9)).status_code == 201
    res = client.delete(f"/api/v1/doctors/me/availability/{block.id}", headers=auth(doctor))
    assert res.status_code == 409
    assert res.json["error"]["code"] == "block_has_bookings"


def test_doctor_cannot_remove_another_doctors_block(client, doctor):
    block = make_block(make_user(Role.DOCTOR))
    res = client.delete(f"/api/v1/doctors/me/availability/{block.id}", headers=auth(doctor))
    assert res.status_code == 404


# --- slots ---


def test_slots_follow_the_doctors_slot_length(client, doctor, patient):
    make_block(doctor, tomorrow_at(9), hours=2)
    assert len(slots(client, doctor, patient)) == 4  # 30-minute default

    doctor.doctor_profile.slot_minutes = 20
    db.session.commit()
    got = slots(client, doctor, patient)
    assert len(got) == 6
    assert got[1] == iso(tomorrow_at(9, 20))


def test_booked_and_past_slots_are_hidden(client, doctor, patient):
    make_block(doctor, tomorrow_at(9), hours=1)
    make_block(doctor, utcnow().replace(second=0, microsecond=0) - timedelta(hours=1), hours=1)
    assert book(client, patient, doctor, tomorrow_at(9)).status_code == 201
    remaining = slots(client, doctor, make_user(Role.PATIENT))
    assert remaining == [iso(tomorrow_at(9, 30))]


def test_slot_window_is_limited(client, doctor, patient):
    res = client.get(
        f"/api/v1/doctors/{doctor.id}/slots",
        query_string={"from": iso(tomorrow_at(0)), "to": iso(tomorrow_at(0) + timedelta(days=40))},
        headers=auth(patient),
    )
    assert res.status_code == 422


# --- booking ---


def test_booking_a_slot(client, doctor, patient):
    make_block(doctor)
    res = book(client, patient, doctor, tomorrow_at(9, 30), visit_type="follow_up")
    assert res.status_code == 201, res.json
    body = res.json
    assert (body["status"], body["visit_type"], body["has_record"]) == (
        "booked",
        "follow_up",
        False,
    )
    assert body["doctor"]["id"] == doctor.id and body["patient"]["id"] == patient.id
    assert audit_entries(action="appointment.book")


def test_offset_datetimes_are_converted_to_utc(client, doctor, patient):
    make_block(doctor)
    # 15:00 in IST is 09:30 UTC.
    local = tomorrow_at(9, 30).astimezone(timezone(timedelta(hours=5, minutes=30)))
    res = book(client, patient, doctor, local)
    assert res.status_code == 201
    assert res.json["starts_at"] == iso(tomorrow_at(9, 30))


def test_same_slot_cannot_be_booked_twice(client, doctor, patient):
    make_block(doctor)
    assert book(client, patient, doctor, tomorrow_at(9)).status_code == 201
    res = book(client, make_user(Role.PATIENT), doctor, tomorrow_at(9))
    assert res.status_code == 409
    assert res.json["error"]["code"] == "slot_taken"


def test_cancelled_slot_can_be_booked_again(client, doctor, patient):
    make_block(doctor)
    make_appointment(patient, doctor, tomorrow_at(9), status=AppointmentStatus.CANCELLED)
    assert book(client, make_user(Role.PATIENT), doctor, tomorrow_at(9)).status_code == 201


def test_patient_cannot_be_in_two_places(client, doctor, patient):
    other = make_user(Role.DOCTOR)
    make_block(doctor)
    make_block(other)
    assert book(client, patient, doctor, tomorrow_at(9)).status_code == 201
    res = book(client, patient, other, tomorrow_at(9))
    assert res.status_code == 409
    assert res.json["error"]["code"] == "patient_busy"


@pytest.mark.parametrize(
    ("when", "code"),
    [
        (lambda: tomorrow_at(13), "slot_unavailable"),  # outside any block
        (lambda: tomorrow_at(9, 10), "slot_unavailable"),  # not on a slot boundary
        (lambda: tomorrow_at(11, 45), "slot_unavailable"),  # would run past the block
    ],
)
def test_booking_outside_availability_is_refused(client, doctor, patient, when, code):
    make_block(doctor, tomorrow_at(9), hours=3)
    res = book(client, patient, doctor, when())
    assert res.status_code == 409
    assert res.json["error"]["code"] == code


def test_booking_in_the_past_is_refused(client, doctor, patient):
    res = book(client, patient, doctor, utcnow() - timedelta(hours=1))
    assert res.status_code == 422
    assert res.json["error"]["code"] == "slot_in_past"


def test_booking_an_unknown_or_inactive_doctor(client, doctor, patient):
    doctor.is_active = False
    db.session.commit()
    assert book(client, patient, doctor, tomorrow_at(9)).status_code == 404


def test_unknown_fields_are_rejected(client, doctor, patient):
    make_block(doctor)
    res = book(client, patient, doctor, tomorrow_at(9), status="completed")
    assert res.status_code == 422
    assert res.json["error"]["details"] == {"status": ["Unknown field."]}


def test_appointment_list_is_scoped_and_paginated(client, doctor, patient):
    for hour in (9, 10, 11):
        make_appointment(patient, doctor, tomorrow_at(hour))
    make_appointment(make_user(Role.PATIENT), doctor, tomorrow_at(12))

    mine = client.get("/api/v1/appointments?per_page=2", headers=auth(patient)).json
    assert (mine["total"], len(mine["items"])) == (3, 2)
    assert client.get("/api/v1/appointments", headers=auth(doctor)).json["total"] == 4
    cancelled = client.get("/api/v1/appointments?status=cancelled", headers=auth(patient)).json
    assert cancelled["total"] == 0


# --- database constraints (the last line of defence against races) ---


def _insert(patient, doctor, starts_at, minutes=30):
    db.session.add(
        Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=minutes),
        )
    )
    db.session.flush()


def test_exclusion_constraint_blocks_overlapping_doctor_appointments(doctor, patient):
    _insert(patient, doctor, tomorrow_at(9))
    other = make_user(Role.PATIENT)
    with (
        pytest.raises(IntegrityError, match="ex_appointments_doctor_no_overlap"),
        db.session.begin_nested(),
    ):
        _insert(other, doctor, tomorrow_at(9, 15))


def test_exclusion_constraint_blocks_overlapping_patient_appointments(doctor, patient):
    _insert(patient, doctor, tomorrow_at(9))
    other = make_user(Role.DOCTOR)
    with (
        pytest.raises(IntegrityError, match="ex_appointments_patient_no_overlap"),
        db.session.begin_nested(),
    ):
        _insert(patient, other, tomorrow_at(9, 15))


def test_exclusion_constraint_blocks_overlapping_blocks(doctor):
    make_block(doctor, tomorrow_at(9), hours=2)
    with (
        pytest.raises(IntegrityError, match="ex_availability_blocks_no_overlap"),
        db.session.begin_nested(),
    ):
        db.session.add(
            AvailabilityBlock(
                doctor_id=doctor.id, starts_at=tomorrow_at(10), ends_at=tomorrow_at(12)
            )
        )
