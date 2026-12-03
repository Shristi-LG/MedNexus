from marshmallow import ValidationError, fields, validate, validates_schema

from app.models import AppointmentStatus, VisitType
from app.schemas import BaseSchema, PageQuery, page_of, trimmed


class _Range(BaseSchema):
    from_ = fields.AwareDateTime(data_key="from")
    to = fields.AwareDateTime()

    @validates_schema
    def check_order(self, data, **_):
        if data.get("from_") and data.get("to") and data["to"] <= data["from_"]:
            raise ValidationError("'to' must be after 'from'.", "to")


class DepartmentSchema(BaseSchema):
    id = fields.Int(required=True)
    name = fields.Str(required=True)
    description = fields.Str(allow_none=True)
    doctor_count = fields.Int()


class DepartmentCreateSchema(BaseSchema):
    name = trimmed(max=100, required=True)
    description = fields.Str(allow_none=True, validate=validate.Length(max=2000))


class DepartmentUpdateSchema(BaseSchema):
    name = trimmed(max=100)
    description = fields.Str(allow_none=True, validate=validate.Length(max=2000))


class SlotQuerySchema(_Range):
    pass


class SlotSchema(BaseSchema):
    starts_at = fields.AwareDateTime(required=True)
    ends_at = fields.AwareDateTime(required=True)


class BlockCreateSchema(BaseSchema):
    starts_at = fields.AwareDateTime(required=True)
    ends_at = fields.AwareDateTime(required=True)

    @validates_schema
    def check_order(self, data, **_):
        if data["ends_at"] <= data["starts_at"]:
            raise ValidationError("ends_at must be after starts_at.", "ends_at")


class BlockSchema(BaseSchema):
    id = fields.Int(required=True)
    starts_at = fields.AwareDateTime(required=True)
    ends_at = fields.AwareDateTime(required=True)
    booked = fields.Int(required=True, metadata={"description": "Active appointments inside"})


class PersonRefSchema(BaseSchema):
    id = fields.Int(required=True)
    full_name = fields.Str(required=True)


class AppointmentCreateSchema(BaseSchema):
    doctor_id = fields.Int(required=True)
    starts_at = fields.AwareDateTime(required=True)
    visit_type = fields.Enum(VisitType, by_value=True, load_default=VisitType.CONSULTATION)


class AppointmentQuerySchema(PageQuery, _Range):
    status = fields.Enum(AppointmentStatus, by_value=True)


class AppointmentSchema(BaseSchema):
    """Scheduling data only. Clinical data lives in the record endpoints."""

    id = fields.Int(required=True)
    starts_at = fields.AwareDateTime(required=True)
    ends_at = fields.AwareDateTime(required=True)
    status = fields.Enum(AppointmentStatus, by_value=True, required=True)
    visit_type = fields.Enum(VisitType, by_value=True, required=True)
    cancelled_at = fields.AwareDateTime(allow_none=True)
    completed_at = fields.AwareDateTime(allow_none=True)
    has_record = fields.Function(lambda a: a.record is not None, required=True)
    patient = fields.Function(
        lambda a: {"id": a.patient_id, "full_name": a.patient.user.full_name}, required=True
    )
    doctor = fields.Function(
        lambda a: {
            "id": a.doctor_id,
            "full_name": a.doctor.user.full_name,
            "department": a.doctor.department.name,
        },
        required=True,
    )


AppointmentPage = page_of(AppointmentSchema, "AppointmentPage")
