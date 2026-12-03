"""SQLAlchemy models. Importing this package registers every table with the metadata."""

from app.models.appointment import Appointment, AppointmentStatus
from app.models.base import utcnow
from app.models.department import Department
from app.models.doctor import AvailabilityBlock, DoctorProfile
from app.models.user import BLOOD_GROUPS, PatientProfile, Role, User

__all__ = [
    "BLOOD_GROUPS",
    "Appointment",
    "AppointmentStatus",
    "AvailabilityBlock",
    "Department",
    "DoctorProfile",
    "PatientProfile",
    "Role",
    "User",
    "utcnow",
]
