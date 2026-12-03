"""Plain helper factories. Milestone 4 replaces these with factory-boy."""

from itertools import count

from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models import Department, DoctorProfile, PatientProfile, Role, User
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


def make_appointment(patient: User, doctor: User, starts_at=None, **kwargs):
    from datetime import timedelta

    from app.models import Appointment, utcnow

    starts_at = starts_at or (utcnow() + timedelta(days=1)).replace(
        minute=0, second=0, microsecond=0
    )
    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=1),
        **kwargs,
    )
    db.session.add(appt)
    db.session.commit()
    return appt
