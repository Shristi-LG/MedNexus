import csv
import io
from datetime import timedelta

import pytest

from app.extensions import db
from app.models import AppointmentStatus, ExportJob, Role, utcnow
from tests.factories import auth, make_appointment, make_record, make_user
from tests.helpers import audit_entries


@pytest.fixture
def visit():
    doctor, patient = make_user(Role.DOCTOR), make_user(Role.PATIENT)
    appt = make_appointment(patient, doctor, status=AppointmentStatus.COMPLETED)
    make_record(appt, diagnosis='=HYPERLINK("http://evil")', items=[{"medicine": "Ibuprofen"}])
    return doctor, patient, appt


def start(client, user, patient, **body):
    return client.post(
        f"/api/v1/patients/{patient.id}/history/export", json=body, headers=auth(user)
    )


def test_export_job_and_download(client, visit):
    _, patient, _ = visit
    res = start(client, patient, patient)
    assert res.status_code == 202, res.json
    job = res.json
    assert (job["status"], job["row_count"]) == ("done", 1)
    assert job["download_url"] == f"/api/v1/exports/{job['job_id']}/download"

    status = client.get(f"/api/v1/exports/{job['job_id']}", headers=auth(patient))
    assert status.json["status"] == "done"

    download = client.get(job["download_url"], headers=auth(patient))
    assert download.status_code == 200
    assert download.mimetype == "text/csv"
    assert "attachment" in download.headers["Content-Disposition"]
    rows = list(csv.DictReader(io.StringIO(download.get_data(as_text=True))))
    assert len(rows) == 1
    diagnosis = next(v for k, v in rows[0].items() if k.lower() == "diagnosis")
    assert diagnosis.startswith("'=")  # formula neutralised
    assert audit_entries(action="history.download")


def test_only_the_requester_can_see_the_job(client, visit):
    doctor, patient, _ = visit
    job_id = start(client, doctor, patient).json["job_id"]
    for other in (patient, make_user(Role.DOCTOR)):
        assert client.get(f"/api/v1/exports/{job_id}", headers=auth(other)).status_code == 404
        res = client.get(f"/api/v1/exports/{job_id}/download", headers=auth(other))
        assert res.status_code == 404


def test_expired_export_is_gone(client, visit):
    _, patient, _ = visit
    job_id = start(client, patient, patient).json["job_id"]
    job = db.session.get(ExportJob, job_id)
    job.expires_at = utcnow() - timedelta(minutes=1)
    db.session.commit()
    res = client.get(f"/api/v1/exports/{job_id}/download", headers=auth(patient))
    assert res.status_code == 410
    assert res.json["error"]["code"] == "export_expired"


def test_export_can_filter_by_visit_type(client, visit):
    _, patient, _ = visit
    res = start(client, patient, patient, visit_type="emergency")
    assert res.json["row_count"] == 0


def test_unrelated_doctor_cannot_export(client, visit):
    _, patient, _ = visit
    assert start(client, make_user(Role.DOCTOR), patient).status_code == 403
