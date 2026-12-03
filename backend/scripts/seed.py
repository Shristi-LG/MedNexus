"""Seed reference data: departments, the first admin and (optionally) demo accounts.

Safe to run repeatedly; existing rows are left alone.

    python -m scripts.seed           # departments + first admin
    python -m scripts.seed --demo    # also one demo doctor and one demo patient
    flask --app wsgi seed [--demo]   # same, via the Flask CLI
"""

import argparse
from collections.abc import Iterator

from flask import current_app
from sqlalchemy import select

from app.extensions import db
from app.models import Department, DoctorProfile, PatientProfile, Role, User
from app.security import hash_password

DEPARTMENTS = {
    "Cardiology": "Diagnosis and treatment of heart conditions, including heart failure, "
    "coronary artery disease and rhythm disorders.",
    "Neurology": "Disorders of the nervous system: the brain, spinal cord and nerves.",
    "General": "Primary care for patients of all ages, managing common illnesses and "
    "promoting overall wellness.",
    "Oncology": "Diagnosis, treatment and care of patients with cancer, using chemotherapy, "
    "radiation therapy and other interventions.",
}

DEMO_PASSWORD = "Demo-Password-123"
DEMO_DOCTOR = {"email": "doctor@mednexus.local", "name": "Dr. Asha Rao", "dept": "Cardiology"}
DEMO_PATIENT = {"email": "patient@mednexus.local", "name": "Ravi Kumar"}


def _user_exists(email: str) -> bool:
    return db.session.scalar(select(User.id).where(User.email == email)) is not None


def seed(demo: bool = False) -> Iterator[str]:
    existing = set(db.session.scalars(select(Department.name)))
    for name, description in DEPARTMENTS.items():
        if name not in existing:
            db.session.add(Department(name=name, description=description))
            yield f"department created: {name}"

    cfg = current_app.config
    admin_email = cfg["FIRST_ADMIN_EMAIL"]
    has_admin = db.session.scalar(select(User.id).where(User.role == Role.ADMIN).limit(1))
    if not has_admin and not _user_exists(admin_email):
        db.session.add(
            User(
                email=admin_email,
                full_name=cfg["FIRST_ADMIN_NAME"],
                role=Role.ADMIN,
                password_hash=hash_password(cfg["FIRST_ADMIN_PASSWORD"]),
            )
        )
        yield f"admin created: {admin_email}"

    if demo:
        if current_app.config["APP_ENV"] == "production":
            raise RuntimeError("Demo accounts are not created in production.")
        db.session.flush()
        if not _user_exists(DEMO_DOCTOR["email"]):
            department = db.session.scalar(
                select(Department).where(Department.name == DEMO_DOCTOR["dept"])
            )
            db.session.add(
                User(
                    email=DEMO_DOCTOR["email"],
                    full_name=DEMO_DOCTOR["name"],
                    role=Role.DOCTOR,
                    password_hash=hash_password(DEMO_PASSWORD),
                    doctor_profile=DoctorProfile(
                        department=department,
                        specialization="Interventional cardiology",
                        experience_years=12,
                    ),
                )
            )
            yield f"demo doctor created: {DEMO_DOCTOR['email']}"
        if not _user_exists(DEMO_PATIENT["email"]):
            db.session.add(
                User(
                    email=DEMO_PATIENT["email"],
                    full_name=DEMO_PATIENT["name"],
                    role=Role.PATIENT,
                    password_hash=hash_password(DEMO_PASSWORD),
                    patient_profile=PatientProfile(),
                )
            )
            yield f"demo patient created: {DEMO_PATIENT['email']}"

    db.session.commit()
    yield "seed complete"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--demo", action="store_true", help="also create demo accounts")
    args = parser.parse_args()

    from app import create_app

    with create_app().app_context():
        for line in seed(demo=args.demo):
            print(line)


if __name__ == "__main__":
    main()
