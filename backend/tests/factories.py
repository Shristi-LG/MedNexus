"""Plain helper factories. Milestone 4 replaces these with factory-boy."""

from datetime import datetime, timedelta
from itertools import count

from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models import (
    Appointment,
    AvailabilityBlock,
    Department,
    DoctorProfile,
    MedicalRecord,
    PatientProfile,
    PrescriptionItem,
    Role,
    User,
    utcnow,
)
from app.security import hash_password

PASSWORD = "Password-123"
_seq = count(1)


def make_department(name: str | None = None) -> Department:
    dept = Department(name=name or f"Department {next(_seq)}")
    db.session.add(dept)
    db.session.commit()
    return dept


def make_user(role: Role | str = Role.PATIENT, **kwargs) -> User:
    role = Role(role)
    n = next(_seq)
    user = User(
        email=kwargs.pop("email", f"{role.value}{n}@example.test"),
        full_name=kwargs.pop("full_name", f"{role.value.title()} {n}"),
        role=role,
        password_hash=hash_password(kwargs.pop("password", PASSWORD)),
        **kwargs,
    )
    if role == Role.PATIENT:
        user.patient_profile = PatientProfile()
    elif role == Role.DOCTOR:
        user.doctor_profile = DoctorProfile(department=make_department())
    db.session.add(user)
    db.session.commit()
    return user


def token(user: User) -> str:
    return create_access_token(identity=str(user.id), additional_claims={"role": user.role.value})


def auth(user: User) -> dict:
    return {"Authorization": f"Bearer {token(user)}"}


def tomorrow_at(hour: int, minute: int = 0) -> datetime:
    """A UTC time tomorrow, safely outside the cancellation cut-off."""
    return (utcnow() + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)


def make_block(doctor: User, starts_at: datetime | None = None, hours: int = 3):
    starts_at = starts_at or tomorrow_at(9)
    block = AvailabilityBlock(
        doctor_id=doctor.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=hours)
    )
    db.session.add(block)
    db.session.commit()
    return block


def make_appointment(patient: User, doctor: User, starts_at=None, **kwargs) -> Appointment:
    starts_at = starts_at or tomorrow_at(9)
    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=doctor.doctor_profile.slot_minutes),
        **kwargs,
    )
    db.session.add(appt)
    db.session.commit()
    return appt


def make_record(appt: Appointment, diagnosis: str = "Seasonal flu", items=()) -> MedicalRecord:
    record = MedicalRecord(
        appointment=appt,
        diagnosis=diagnosis,
        created_by=appt.doctor_id,
        prescription_items=[PrescriptionItem(**item) for item in items],
    )
    db.session.add(record)
    db.session.commit()
    return record
