"""Accounts and profiles: self-service profiles and admin user management."""

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.audit import audit
from app.errors import EmailTaken, Forbidden, ValidationFailed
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
from app.services import get_or_404, like_pattern, paginate
from app.services.auth import email_taken
from app.services.tokens import revoke_all

PATIENT_PROFILE_FIELDS = ("phone", "date_of_birth", "gender", "blood_group")
DOCTOR_PROFILE_FIELDS = ("specialization", "experience_years", "education", "bio", "slot_minutes")


def _commit_or_email_conflict() -> None:
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise EmailTaken() from None


def _non_admin(user_id: int) -> User:
    user = get_or_404(User, user_id, "User not found.")
    if user.role == Role.ADMIN:
        raise Forbidden("Admin accounts are protected.", code="admin_protected")
    return user


def _department(department_id: int) -> Department:
    department = db.session.get(Department, department_id)
    if department is None:
        raise ValidationFailed(
            "Unknown department.", details={"department_id": ["Department not found."]}
        )
    return department


# --- self-service profiles ---


def update_patient(patient: User, data: dict) -> User:
    if "full_name" in data:
        patient.full_name = data["full_name"]
    if patient.patient_profile is None:
        patient.patient_profile = PatientProfile()
    for field in PATIENT_PROFILE_FIELDS:
        if field in data:
            setattr(patient.patient_profile, field, data[field] or None)
    db.session.commit()
    return patient


def update_doctor(doctor_user: User, data: dict) -> DoctorProfile:
    doctor = doctor_user.doctor_profile
    if "full_name" in data:
        doctor_user.full_name = data["full_name"]
    for field in DOCTOR_PROFILE_FIELDS:
        if field in data:
            setattr(doctor, field, data[field])
    db.session.commit()
    return doctor


# --- admin ---


def stats() -> dict:
    def count(query) -> int:
        return db.session.scalar(query) or 0

    active = User.is_active.is_(True)
    by_status = dict(
        db.session.execute(
            select(Appointment.status, func.count()).group_by(Appointment.status)
        ).all()
    )
    return {
        "patients": count(select(func.count()).where(User.role == Role.PATIENT, active)),
        "doctors": count(select(func.count()).where(User.role == Role.DOCTOR, active)),
        "departments": count(select(func.count()).select_from(Department)),
        "appointments": {s.value: by_status.get(s, 0) for s in AppointmentStatus},
        "upcoming": count(
            select(func.count()).where(
                Appointment.status == AppointmentStatus.BOOKED, Appointment.starts_at > utcnow()
            )
        ),
    }


def search_users(role=None, q=None, active=None, page=1, per_page=20) -> dict:
    query = select(User)
    if role is not None:
        query = query.where(User.role == role)
    if q:
        pattern = like_pattern(q)
        query = query.where(
            or_(User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"))
        )
    if active is not None:
        query = query.where(User.is_active.is_(active))
    return paginate(query.order_by(User.created_at.desc(), User.id.desc()), page, per_page)


def create_doctor(data: dict) -> User:
    if email_taken(data["email"]):
        raise EmailTaken()
    profile = DoctorProfile(
        department=_department(data["department_id"]),
        **{k: data.get(k) for k in ("specialization", "experience_years", "education")},
    )
    user = User(
        full_name=data["full_name"],
        email=data["email"],
        role=Role.DOCTOR,
        password_hash=hash_password(data["password"]),
        doctor_profile=profile,
    )
    db.session.add(user)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise EmailTaken() from None
    audit("user.create", "user", user.id, details={"role": "doctor"})
    db.session.commit()
    return user


def update_user(user_id: int, data: dict) -> User:
    user = get_or_404(User, user_id, "User not found.")
    changed: list[str] = []

    if "full_name" in data and data["full_name"] != user.full_name:
        user.full_name = data["full_name"]
        changed.append("full_name")
    if "email" in data and data["email"].lower() != user.email.lower():
        if email_taken(data["email"], exclude_user_id=user.id):
            raise EmailTaken()
        user.email = data["email"]
        changed.append("email")
    if "department_id" in data:
        if user.role != Role.DOCTOR:
            raise ValidationFailed(
                "Only doctors belong to a department.",
                details={"department_id": ["Not applicable to this user."]},
            )
        department = _department(data["department_id"])
        if user.doctor_profile.department_id != department.id:
            user.doctor_profile.department = department
            changed.append("department")
    if "password" in data:
        user.password_hash = hash_password(data["password"])
        revoke_all(user.id)  # a password reset ends existing sessions
        changed.append("password")

    if changed:
        audit("user.update", "user", user.id, details={"fields": changed})
    _commit_or_email_conflict()
    return user


def set_blacklisted(user_id: int, value: bool) -> User:
    user = _non_admin(user_id)
    if user.is_blacklisted != value:
        user.is_blacklisted = value
        if value:
            revoke_all(user.id)
        audit("user.blacklist" if value else "user.unblacklist", "user", user.id)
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
