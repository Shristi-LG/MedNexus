"""Accounts and profiles: admin user management, doctor creation, self-service profiles."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.audit import audit
from app.errors import BadRequest, Conflict, Forbidden, NotFound
from app.extensions import db
from app.models import (
    Appointment,
    AppointmentStatus,
    Department,
    DoctorProfile,
    PatientProfile,
    Role,
    User,
    utcnow,
)
from app.security import hash_password
from app.services import get_or_404
from app.services.auth import email_taken, normalise_email, validate_password
from app.services.tokens import revoke_all


def _commit_or_email_conflict() -> None:
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise Conflict("Email already in use.", code="email_taken") from None


def _non_admin(user_id: int) -> User:
    user = get_or_404(User, user_id, "User not found.")
    if user.role == Role.ADMIN:
        raise Forbidden("Admin accounts are protected.", code="admin_protected")
    return user


def admin_overview() -> dict:
    now = utcnow()
    count = db.func.count

    def scalar(query):
        return db.session.scalar(query) or 0

    upcoming = select(Appointment).where(
        Appointment.starts_at > now, Appointment.status == AppointmentStatus.BOOKED
    )
    return {
        "stats": {
            "patients": scalar(select(count()).where(User.role == Role.PATIENT)),
            "doctors": scalar(select(count()).where(User.role == Role.DOCTOR)),
            "totalAppointments": scalar(select(count()).select_from(Appointment)),
            "upcoming": scalar(select(count()).select_from(upcoming.subquery())),
        },
        "doctors": list(
            db.session.scalars(
                select(DoctorProfile).join(DoctorProfile.user).order_by(User.full_name)
            )
        ),
        "patients": list(
            db.session.scalars(
                select(User).where(User.role == Role.PATIENT).order_by(User.full_name)
            )
        ),
        "appointments": list(db.session.scalars(upcoming.order_by(Appointment.starts_at))),
        "departments": list(db.session.scalars(select(Department).order_by(Department.name))),
    }


def create_doctor(name, email, password, department_id) -> DoctorProfile:
    email = normalise_email(email)
    name = name.strip() if isinstance(name, str) else ""
    if not all([name, email, password, department_id]):
        raise BadRequest("Missing fields.")
    validate_password(password)
    if email_taken(email):
        raise Conflict("Email already in use.", code="email_taken")
    department = db.session.get(Department, department_id)
    if department is None:
        raise BadRequest("Invalid department.", code="invalid_department")

    doctor = DoctorProfile(department=department)
    user = User(
        full_name=name,
        email=email,
        role=Role.DOCTOR,
        password_hash=hash_password(password),
        doctor_profile=doctor,
    )
    db.session.add(user)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise Conflict("Email already in use.", code="email_taken") from None
    audit("user.create", "user", user.id, details={"role": "doctor"})
    db.session.commit()
    return doctor


def _set_blacklisted(user: User, value: bool) -> None:
    if user.role == Role.ADMIN:
        raise Forbidden("Cannot blacklist an admin.", code="admin_protected")
    user.is_blacklisted = value
    if value:
        revoke_all(user.id)
    audit("user.blacklist" if value else "user.unblacklist", "user", user.id)


def update_user(user_id: int, data: dict) -> User:
    user = get_or_404(User, user_id, "User not found.")
    changed: list[str] = []

    name = str(data.get("name") or "").strip()
    if name and name != user.full_name:
        user.full_name = name
        changed.append("name")
    new_email = normalise_email(data.get("email"))
    if new_email and new_email.lower() != user.email.lower():
        if email_taken(new_email, exclude_user_id=user.id):
            raise Conflict("Email already in use.", code="email_taken")
        user.email = new_email
        changed.append("email")

    if data.get("department_id") and user.role == Role.DOCTOR:
        department = db.session.get(Department, data["department_id"])
        if department is None:
            raise NotFound("Department not found.")
        if user.doctor_profile is None:
            user.doctor_profile = DoctorProfile(department=department)
            changed.append("department")
        elif user.doctor_profile.department_id != department.id:
            user.doctor_profile.department = department
            changed.append("department")

    if "is_blacklisted" in data and bool(data["is_blacklisted"]) != user.is_blacklisted:
        _set_blacklisted(user, bool(data["is_blacklisted"]))

    if data.get("password"):
        validate_password(data["password"])
        user.password_hash = hash_password(data["password"])
        revoke_all(user.id)  # a password reset ends existing sessions
        changed.append("password")

    if changed:
        audit("user.update", "user", user.id, details={"fields": changed})
    _commit_or_email_conflict()
    return user


def toggle_blacklist(user_id: int) -> User:
    user = _non_admin(user_id)
    _set_blacklisted(user, not user.is_blacklisted)
    db.session.commit()
    return user


def deactivate_user(user_id: int) -> User:
    """Soft delete: the account can no longer sign in, but every record is kept."""
    user = _non_admin(user_id)
    if user.is_active:
        user.is_active = False
        user.deactivated_at = utcnow()
        revoke_all(user.id)
        audit("user.deactivate", "user", user.id, details={"role": user.role.value})
        db.session.commit()
    return user


def update_patient_profile(patient: User, data: dict) -> User:
    if data.get("name"):
        patient.full_name = str(data["name"]).strip()
    if "phone" in data:
        if patient.patient_profile is None:
            patient.patient_profile = PatientProfile()
        patient.patient_profile.phone = data.get("phone") or None
    db.session.commit()
    return patient


def update_doctor_profile(doctor_user: User, data: dict) -> DoctorProfile:
    doctor = doctor_user.doctor_profile
    if doctor is None:
        raise NotFound("Doctor profile not found.")
    if "experience_years" in data and data["experience_years"] not in (None, ""):
        try:
            years = int(data["experience_years"])
        except (TypeError, ValueError):
            raise BadRequest("experience_years must be a whole number.") from None
        if years < 0:
            raise BadRequest("experience_years cannot be negative.")
        doctor.experience_years = years
    for field, column in (
        ("bio", "bio"),
        ("specialization_details", "specialization"),
        ("education", "education"),
    ):
        if field in data:
            setattr(doctor, column, data[field])
    if data.get("name"):
        doctor_user.full_name = str(data["name"]).strip()
    db.session.commit()
    return doctor
