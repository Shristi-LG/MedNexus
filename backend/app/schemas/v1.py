"""Hand-written serialisers that reproduce the v1 response shapes the Vue app reads.

Milestone 3 replaces these with Marshmallow schemas on the /api/v1 endpoints.
"""

from app.models import Appointment, AvailabilityBlock, Department, DoctorProfile, User
from app.utils import isoformat_z


def user(u: User) -> dict:
    profile = u.patient_profile
    return {
        "id": u.id,
        "name": u.full_name,
        "email": u.email,
        "role": u.role.value,
        "is_blacklisted": u.is_blacklisted,
        "created_at": isoformat_z(u.created_at),
        "phone": profile.phone if profile else None,
    }


def department(d: Department) -> dict:
    return {"id": d.id, "name": d.name, "description": d.description}


def doctor(d: DoctorProfile) -> dict:
    return {
        "id": d.user_id,
        "user_id": d.user_id,
        "name": d.user.full_name,
        "email": d.user.email,
        "is_blacklisted": d.user.is_blacklisted,
        "department": d.department.name if d.department else "N/A",
        "department_id": d.department_id,
        "created_at": isoformat_z(d.user.created_at),
        "bio": d.bio or "This doctor has not provided a biography yet.",
        "specialization_details": d.specialization or (d.department.name if d.department else ""),
        "experience_years": d.experience_years or 0,
        "education": d.education or "Not specified",
    }


def appointment(a: Appointment) -> dict:
    p = a.prescription if isinstance(a.prescription, dict) else {}
    return {
        "id": a.id,
        "patient_name": a.patient.user.full_name,
        "patient_id": a.patient_id,
        "doctor_name": a.doctor.user.full_name,
        "doctor_id": a.doctor_id,
        "department": a.doctor.department.name,
        "datetime": isoformat_z(a.starts_at),
        "status": a.status.value,
        "diagnosis": a.diagnosis,
        "treatment_notes": a.treatment_notes,
        "prescription": p.get("prescription_text", ""),
        "medicines": p.get("medicines", []),
        "visit_type": p.get("visit_type", ""),
        "test_done": p.get("test_done", ""),
    }


def availability_block(b: AvailabilityBlock) -> dict:
    return {
        "id": b.id,
        "doctor_id": b.doctor_id,
        "start_time": isoformat_z(b.starts_at),
        "end_time": isoformat_z(b.ends_at),
    }
