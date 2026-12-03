"""Plain helper factories. Milestone 4 replaces these with factory-boy."""

from itertools import count

from app.extensions import db
from app.models import Department, DoctorProfile, PatientProfile, Role, User
from app.security import hash_password, issue_access_token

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


def auth(user: User) -> dict:
    return {"Authorization": f"Bearer {issue_access_token(user)}"}
