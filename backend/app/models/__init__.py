"""SQLAlchemy models. Importing this package registers every table with the metadata."""

from app.models.appointment import Appointment, AppointmentStatus, VisitType
from app.models.audit import AuditLog, AuditOutcome
from app.models.auth import RefreshToken
from app.models.base import utcnow
from app.models.department import Department
from app.models.doctor import AvailabilityBlock, DoctorProfile
from app.models.export import ExportJob, ExportStatus
from app.models.record import MedicalRecord, PrescriptionItem
from app.models.user import BLOOD_GROUPS, PatientProfile, Role, User

__all__ = [
    "BLOOD_GROUPS",
    "Appointment",
    "AppointmentStatus",
    "AuditLog",
    "AuditOutcome",
    "AvailabilityBlock",
    "Department",
    "DoctorProfile",
    "ExportJob",
    "ExportStatus",
    "MedicalRecord",
    "PatientProfile",
    "PrescriptionItem",
    "RefreshToken",
    "Role",
    "User",
    "VisitType",
    "utcnow",
]
