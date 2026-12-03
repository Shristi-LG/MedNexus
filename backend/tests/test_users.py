from app.extensions import db
from app.models import AppointmentStatus, MedicalRecord, Role, User
from tests.factories import (
    PASSWORD,
    auth,
    make_appointment,
    make_department,
    make_record,
    make_user,
)
from tests.helpers import audit_entries


def test_deactivating_a_patient_keeps_appointments_and_records(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    appt = make_appointment(patient, doctor, status=AppointmentStatus.COMPLETED)
    record = make_record(appt, diagnosis="Asthma")
    admin = make_user(Role.ADMIN)

    res = client.post(f"/api/v1/admin/users/{patient.id}/deactivate", headers=auth(admin))
    assert res.status_code == 200
    assert res.json["is_active"] is False

    db.session.expire_all()
    assert db.session.get(User, patient.id).deactivated_at is not None
    assert db.session.get(MedicalRecord, record.id).diagnosis == "Asthma"
    [entry] = audit_entries(action="user.deactivate")
    assert (entry.actor_id, entry.resource_id) == (admin.id, patient.id)

    login = client.post("/api/v1/auth/login", json={"email": patient.email, "password": PASSWORD})
    assert login.status_code == 403
    assert login.json["error"]["code"] == "account_disabled"


def test_admins_are_protected(client):
    admin, other_admin = make_user(Role.ADMIN), make_user(Role.ADMIN)
    headers = auth(admin)
    url = f"/api/v1/admin/users/{other_admin.id}"
    assert client.post(f"{url}/deactivate", headers=headers).status_code == 403
    res = client.post(f"{url}/blacklist", json={"blacklisted": True}, headers=headers)
    assert res.status_code == 403


def test_deactivated_doctor_is_hidden_from_the_directory(client):
    doctor = make_user(Role.DOCTOR)
    patient = make_user(Role.PATIENT)
    dept_id = doctor.doctor_profile.department_id
    client.post(f"/api/v1/admin/users/{doctor.id}/deactivate", headers=auth(make_user("admin")))
    res = client.get(f"/api/v1/departments/{dept_id}/doctors", headers=auth(patient))
    assert res.json == []
    assert client.get(f"/api/v1/doctors/{doctor.id}", headers=auth(patient)).status_code == 404


def test_blacklisting_is_explicit_and_audited(client):
    patient = make_user(Role.PATIENT)
    admin = make_user(Role.ADMIN)
    url = f"/api/v1/admin/users/{patient.id}/blacklist"
    assert client.post(url, json={"blacklisted": True}, headers=auth(admin)).json["is_blacklisted"]
    client.post(url, json={"blacklisted": False}, headers=auth(admin))
    assert [e.action for e in audit_entries(resource_id=patient.id)] == [
        "user.blacklist",
        "user.unblacklist",
    ]
    assert client.post(url, json={}, headers=auth(admin)).status_code == 422


def test_admin_user_update_logs_changed_field_names(client):
    patient = make_user(Role.PATIENT)
    res = client.patch(
        f"/api/v1/admin/users/{patient.id}",
        json={"full_name": "New Name", "password": "another-password"},
        headers=auth(make_user(Role.ADMIN)),
    )
    assert res.status_code == 200
    assert res.json["full_name"] == "New Name"
    [entry] = audit_entries(action="user.update")
    assert entry.details == {"fields": ["full_name", "password"]}


def test_admin_creates_a_doctor(client):
    dept = make_department()
    res = client.post(
        "/api/v1/admin/doctors",
        json={
            "full_name": "Dr Meera Iyer",
            "email": "meera@example.test",
            "password": "doctor-password",
            "department_id": dept.id,
            "specialization": "Cardiology",
        },
        headers=auth(make_user(Role.ADMIN)),
    )
    assert res.status_code == 201, res.json
    assert res.json["role"] == "doctor"
    assert res.json["department"] == {"id": dept.id, "name": dept.name}
    assert audit_entries(action="user.create")


def test_admin_searches_users(client):
    make_user(Role.PATIENT, full_name="Zoya Khan")
    make_user(Role.DOCTOR, full_name="Zoya Doctor")
    admin = make_user(Role.ADMIN)
    res = client.get("/api/v1/admin/users?q=zoya&role=patient", headers=auth(admin))
    assert res.status_code == 200
    assert [u["full_name"] for u in res.json["items"]] == ["Zoya Khan"]


def test_admin_stats(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    make_appointment(patient, doctor)
    res = client.get("/api/v1/admin/stats", headers=auth(make_user(Role.ADMIN)))
    assert res.status_code == 200
    assert res.json["appointments"]["booked"] >= 1
    assert res.json["upcoming"] >= 1


def test_department_names_are_unique_ignoring_case(client):
    admin = make_user(Role.ADMIN)
    res = client.post("/api/v1/admin/departments", json={"name": "Oncology"}, headers=auth(admin))
    assert res.status_code == 201
    dup = client.post("/api/v1/admin/departments", json={"name": "oncology"}, headers=auth(admin))
    assert dup.status_code == 409
    assert dup.json["error"]["code"] == "name_taken"

    renamed = client.patch(
        f"/api/v1/admin/departments/{res.json['id']}",
        json={"description": "Cancer care"},
        headers=auth(admin),
    )
    assert renamed.json["description"] == "Cancer care"
    assert [e.action for e in audit_entries(resource_type="department")] == [
        "department.create",
        "department.update",
    ]


def test_patient_updates_own_profile(client):
    patient = make_user(Role.PATIENT)
    res = client.patch(
        "/api/v1/patients/me",
        json={"phone": "+91 98765 43210", "blood_group": "O+", "date_of_birth": "1990-04-01"},
        headers=auth(patient),
    )
    assert res.status_code == 200, res.json
    assert (res.json["blood_group"], res.json["date_of_birth"]) == ("O+", "1990-04-01")
    bad = client.patch("/api/v1/patients/me", json={"blood_group": "Z"}, headers=auth(patient))
    assert bad.status_code == 422


def test_doctor_updates_slot_length(client):
    doctor = make_user(Role.DOCTOR)
    res = client.patch("/api/v1/doctors/me", json={"slot_minutes": 15}, headers=auth(doctor))
    assert res.status_code == 200
    assert res.json["slot_minutes"] == 15
    bad = client.patch("/api/v1/doctors/me", json={"slot_minutes": 7}, headers=auth(doctor))
    assert bad.status_code == 422
