from app.extensions import db
from app.models import Appointment, AppointmentStatus, Role, User
from tests.factories import PASSWORD, auth, make_appointment, make_user
from tests.helpers import audit_entries


def test_deactivating_a_patient_keeps_appointments_and_records(client):
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    appt = make_appointment(patient, doctor, status=AppointmentStatus.COMPLETED, diagnosis="Asthma")
    admin = make_user(Role.ADMIN)

    res = client.post(f"/api/admin/users/{patient.id}/deactivate", headers=auth(admin))
    assert res.status_code == 200
    assert res.json["user"]["is_active"] is False

    db.session.expire_all()
    assert db.session.get(User, patient.id).deactivated_at is not None
    kept = db.session.get(Appointment, appt.id)
    assert kept is not None and kept.diagnosis == "Asthma"
    [entry] = audit_entries(action="user.deactivate")
    assert (entry.actor_id, entry.resource_id) == (admin.id, patient.id)

    login = client.post(
        "/api/login", json={"email": patient.email, "password": PASSWORD, "role": "patient"}
    )
    assert login.status_code == 403
    assert login.json["error"]["code"] == "account_disabled"


def test_v1_delete_route_now_deactivates(client):
    patient = make_user(Role.PATIENT)
    res = client.delete(f"/api/admin/users/{patient.id}", headers=auth(make_user(Role.ADMIN)))
    assert res.status_code == 200
    db.session.expire_all()
    assert db.session.get(User, patient.id).is_active is False


def test_admins_are_protected(client):
    admin, other_admin = make_user(Role.ADMIN), make_user(Role.ADMIN)
    for path in ("deactivate", "blacklist"):
        res = client.post(f"/api/admin/users/{other_admin.id}/{path}", headers=auth(admin))
        assert res.status_code == 403


def test_deactivated_doctor_is_hidden_from_the_directory(client):
    doctor = make_user(Role.DOCTOR)
    patient = make_user(Role.PATIENT)
    dept_id = doctor.doctor_profile.department_id
    client.post(f"/api/admin/users/{doctor.id}/deactivate", headers=auth(make_user(Role.ADMIN)))
    res = client.get(f"/api/departments/{dept_id}/doctors", headers=auth(patient))
    assert res.json["doctors"] == []


def test_blacklisting_is_audited(client):
    patient = make_user(Role.PATIENT)
    admin = make_user(Role.ADMIN)
    client.post(f"/api/admin/users/{patient.id}/blacklist", headers=auth(admin))
    client.post(f"/api/admin/users/{patient.id}/blacklist", headers=auth(admin))
    assert [e.action for e in audit_entries(resource_id=patient.id)] == [
        "user.blacklist",
        "user.unblacklist",
    ]


def test_admin_user_update_logs_changed_field_names(client):
    patient = make_user(Role.PATIENT)
    admin = make_user(Role.ADMIN)
    res = client.put(
        f"/api/admin/users/{patient.id}",
        json={"name": "New Name", "password": "another-password"},
        headers=auth(admin),
    )
    assert res.status_code == 200
    [entry] = audit_entries(action="user.update")
    assert entry.details == {"fields": ["name", "password"]}
