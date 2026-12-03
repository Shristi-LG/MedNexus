from marshmallow import fields, pre_load, validate

from app.models import BLOOD_GROUPS, Role
from app.schemas import BaseSchema, PageQuery, page_of, trimmed

SLOT_LENGTHS = (10, 15, 20, 30, 45, 60)


def _strip_strings(_schema, data, **_):
    if isinstance(data, dict):
        return {k: v.strip() if isinstance(v, str) else v for k, v in data.items()}
    return data


class UserSchema(BaseSchema):
    id = fields.Int(required=True)
    email = fields.Email(required=True)
    full_name = fields.Str(required=True)
    role = fields.Enum(Role, by_value=True, required=True)
    is_active = fields.Bool(required=True)
    is_blacklisted = fields.Bool(required=True)
    created_at = fields.AwareDateTime(required=True)
    deactivated_at = fields.AwareDateTime(allow_none=True)


class DepartmentRefSchema(BaseSchema):
    id = fields.Int(required=True)
    name = fields.Str(required=True)


class DoctorSchema(BaseSchema):
    """A doctor as shown in the directory."""

    id = fields.Int(attribute="user_id", required=True)
    full_name = fields.Function(lambda d: d.user.full_name, required=True)
    email = fields.Function(lambda d: d.user.email)
    department = fields.Nested(DepartmentRefSchema, required=True)
    specialization = fields.Str(allow_none=True)
    experience_years = fields.Int(allow_none=True)
    education = fields.Str(allow_none=True)
    bio = fields.Str(allow_none=True)
    slot_minutes = fields.Int(required=True)


class PatientProfileSchema(BaseSchema):
    date_of_birth = fields.Date(allow_none=True)
    gender = fields.Str(allow_none=True)
    phone = fields.Str(allow_none=True)
    blood_group = fields.Str(allow_none=True)


class PatientSchema(UserSchema):
    """A patient's own account and profile."""

    date_of_birth = fields.Date(attribute="patient_profile.date_of_birth", allow_none=True)
    gender = fields.Str(attribute="patient_profile.gender", allow_none=True)
    phone = fields.Str(attribute="patient_profile.phone", allow_none=True)
    blood_group = fields.Str(attribute="patient_profile.blood_group", allow_none=True)


class MeSchema(UserSchema):
    patient = fields.Nested(PatientProfileSchema, attribute="patient_profile", allow_none=True)
    doctor = fields.Nested(DoctorSchema, attribute="doctor_profile", allow_none=True)


class PatientUpdateSchema(BaseSchema):
    full_name = trimmed(max=120)
    phone = fields.Str(allow_none=True, validate=validate.Regexp(r"^[0-9+\-() ]{6,20}$"))
    date_of_birth = fields.Date(allow_none=True)
    gender = fields.Str(
        allow_none=True, validate=validate.OneOf(["female", "male", "other", "prefer_not_to_say"])
    )
    blood_group = fields.Str(allow_none=True, validate=validate.OneOf(BLOOD_GROUPS))

    _strip = pre_load(_strip_strings)


class DoctorUpdateSchema(BaseSchema):
    full_name = trimmed(max=120)
    specialization = fields.Str(allow_none=True, validate=validate.Length(max=200))
    experience_years = fields.Int(allow_none=True, validate=validate.Range(min=0, max=70))
    education = fields.Str(allow_none=True, validate=validate.Length(max=500))
    bio = fields.Str(allow_none=True, validate=validate.Length(max=4000))
    slot_minutes = fields.Int(validate=validate.OneOf(SLOT_LENGTHS))

    _strip = pre_load(_strip_strings)


# --- admin ---


class AdminUserSchema(UserSchema):
    department = fields.Function(
        lambda u: (
            {"id": u.doctor_profile.department.id, "name": u.doctor_profile.department.name}
            if u.doctor_profile
            else None
        ),
        allow_none=True,
    )
    phone = fields.Function(lambda u: u.patient_profile.phone if u.patient_profile else None)


AdminUserPage = page_of(AdminUserSchema, "AdminUserPage")


class UserQuerySchema(PageQuery):
    role = fields.Enum(Role, by_value=True)
    q = fields.Str(validate=validate.Length(max=100))
    active = fields.Bool()


class DoctorCreateSchema(BaseSchema):
    full_name = trimmed(max=120, required=True)
    email = fields.Email(required=True)
    password = fields.Str(required=True, load_only=True, validate=validate.Length(min=8, max=128))
    department_id = fields.Int(required=True)
    specialization = fields.Str(allow_none=True, validate=validate.Length(max=200))
    experience_years = fields.Int(allow_none=True, validate=validate.Range(min=0, max=70))
    education = fields.Str(allow_none=True, validate=validate.Length(max=500))

    _strip = pre_load(_strip_strings)


class AdminUserUpdateSchema(BaseSchema):
    full_name = trimmed(max=120)
    email = fields.Email()
    password = fields.Str(load_only=True, validate=validate.Length(min=8, max=128))
    department_id = fields.Int()

    _strip = pre_load(_strip_strings)


class BlacklistSchema(BaseSchema):
    blacklisted = fields.Bool(required=True)


class StatsSchema(BaseSchema):
    patients = fields.Int(required=True)
    doctors = fields.Int(required=True)
    departments = fields.Int(required=True)
    appointments = fields.Dict(keys=fields.Str(), values=fields.Int(), required=True)
    upcoming = fields.Int(required=True)
    upcoming = fields.Int(required=True)
